"""The stock templates of Plone, patched by the add-on in ``addon``."""

import pytest
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.component import queryMultiAdapter
from zope.interface import alsoProvides
from zope.interface import noLongerProvides

from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID
from plone.app.textfield.value import RichTextValue
from plone.weaver.tests.addon.interfaces import IBrokenLayer
from plone.weaver.tests.addon.interfaces import IShopLayer
from plone.weaver.tests.addon.interfaces import IThemeLayer


LISTINGS = ["listing_view", "summary_view", "tabular_view", "full_view", "album_view"]


class FillingView(BrowserView):
    index = ViewPageTemplateFile("addon/templates/page.pt")


@pytest.fixture
def portal(integration):
    portal = integration["portal"]
    setRoles(portal, TEST_USER_ID, ["Manager"])
    portal.invokeFactory("Folder", "products", title="Products")
    for name in ("Chair", "Table"):
        portal.products.invokeFactory("Document", name.lower(), title=name, description="Oak")
    portal.invokeFactory("Collection", "all", title="All products")
    portal["all"].query = [
        {
            "i": "portal_type",
            "o": "plone.app.querystring.operation.selection.any",
            "v": ["Document"],
        }
    ]
    portal["all"].text = RichTextValue("<p>Intro</p>", "text/html", "text/html")
    return portal


@pytest.fixture
def request_(integration):
    return integration["request"]


@pytest.fixture
def shop(request_):
    alsoProvides(request_, IShopLayer)


@pytest.fixture
def theme(request_):
    alsoProvides(request_, IThemeLayer)


def render(context, name):
    return context.restrictedTraverse(name)()


class TestMainTemplate:
    def test_stock_without_the_layer(self, portal):
        html = render(portal.products.chair, "document_view")
        assert "portal-footer-wrapper" in html
        assert "basket" not in html
        assert "teaser" not in html

    def test_patch_uses_the_variables_of_the_template(self, portal, shop):
        html = render(portal.products.chair, "document_view")
        assert '<div id="basket">http://nohost/plone/basket</div>' in html
        assert "shop.basket" not in html

    def test_two_addons_patch_the_same_template(self, portal, shop, theme):
        html = render(portal.products.chair, "document_view")
        assert '<div class="themed" id="basket">' in html
        assert '<p id="teaser">Default teaser</p>' in html
        assert "theme-footer" in html
        assert "portal-footer-wrapper" not in html

    def test_patch_is_skipped_together_with_the_one_it_depends_on(self, portal, theme):
        html = render(portal.products.chair, "document_view")
        assert "theme-footer" in html
        assert "basket" not in html

    def test_variant_follows_the_request(self, portal, request_):
        document = portal.products.chair
        alsoProvides(request_, IShopLayer)
        assert "basket" in render(document, "document_view")
        noLongerProvides(request_, IShopLayer)
        assert "basket" not in render(document, "document_view")

    def test_view_fills_a_slot_a_patch_added(self, portal, request_, theme):
        html = FillingView(portal, request_).index()
        assert "Filled teaser" in html
        assert "Default teaser" not in html
        assert '<p id="my-content">Content</p>' in html

    def test_view_that_fills_the_new_slot_still_renders_without_the_patch(self, portal, request_):
        html = FillingView(portal, request_).index()
        assert "teaser" not in html
        assert '<p id="my-content">Content</p>' in html

    @pytest.mark.parametrize("name", ["@@overview-controlpanel", "@@site-controlpanel", "@@search"])
    def test_other_stock_pages(self, portal, shop, name):
        assert 'id="basket"' in render(portal, name)


class TestViewlets:
    def test_viewlet_whose_class_names_the_template(self, portal, shop):
        html = render(portal.products.chair, "document_view")
        assert 'class="shop-logo"' in html
        assert 'data-manager="plone.portalheader"' in html
        assert '<span id="shop-name">Plone site</span>' in html

    def test_patch_inside_a_repeat(self, portal, shop):
        html = render(portal.products.chair, "document_view")
        assert "Chair (2 deep)</li>" in html

    def test_stock_without_the_layer(self, portal):
        assert "shop-" not in render(portal.products.chair, "document_view")


@pytest.mark.parametrize("container", ["products", "all"])
class TestListingViews:
    @pytest.mark.parametrize("name", LISTINGS)
    def test_stock_without_the_layer(self, portal, container, name):
        assert "shop-" not in render(portal[container], name)

    @pytest.mark.parametrize("name", LISTINGS)
    def test_main_template_patch_applies(self, portal, shop, container, name):
        assert 'id="basket"' in render(portal[container], name)

    @pytest.mark.parametrize("name", ["listing_view", "summary_view", "full_view"])
    def test_patched_macro_reaches_the_views_that_use_it(self, portal, shop, container, name):
        assert '<p class="shop-count">2 products</p>' in render(portal[container], name)

    @pytest.mark.parametrize("name", ["listing_view", "summary_view"])
    def test_nested_macro_with_the_item_in_scope(self, portal, shop, container, name):
        html = render(portal[container], name)
        assert html.count('<span class="shop-price">Price of Chair</span>') == 1
        assert html.count('<span class="shop-price">Price of Table</span>') == 1

    def test_slot_default_shows_only_where_no_view_fills_the_slot(self, portal, shop, container):
        assert render(portal[container], "listing_view").count("shop-entry") == 2
        assert "shop-entry" not in render(portal[container], "summary_view")
        assert "shop-entry" not in render(portal[container], "full_view")

    def test_view_with_its_own_patch_on_top_of_a_patched_macro(self, portal, shop, container):
        html = render(portal[container], "summary_view")
        assert html.count('<span class="shop-summary">Summary of Chair</span>') == 1

    def test_tabular_view(self, portal, shop, container):
        html = render(portal[container], "tabular_view")
        assert html.count('<td class="shop-cell">Cell of Chair</td>') == 1

    @pytest.mark.parametrize("name", ["listing_view", "summary_view", "tabular_view"])
    def test_batch_navigation(self, portal, shop, request_, container, name):
        request_.form["b_size"] = "1"
        html = render(portal[container], name)
        assert '<p class="shop-batch">Page 1</p>' in html


class TestDerivedTemplates:
    def test_view_renders_the_derived_template(self, portal):
        html = render(portal.products, "cards_view")
        assert '<div class="card">Card Chair</div>' in html
        assert "mb-3 row" not in html
        assert "portal-footer-wrapper" in html

    def test_original_stays_as_it_is(self, portal):
        html = render(portal.products, "listing_view")
        assert 'class="card"' not in html
        assert "mb-3 row" in html

    def test_patches_of_the_original_flow_in(self, portal, request_):
        assert "shop-count" not in render(portal.products, "cards_view")
        alsoProvides(request_, IShopLayer)
        assert '<p class="shop-count">2 products</p>' in render(portal.products, "cards_view")

    def test_derived_template_can_be_patched(self, portal, theme):
        html = render(portal.products, "cards_view")
        assert '<div class="card">Card Chair<i>themed</i></div>' in html

    def test_page_requires_its_layer_and_context(self, portal, request_):
        assert queryMultiAdapter((portal.products, request_), name="big_cards_view") is None
        assert queryMultiAdapter((portal.products.chair, request_), name="cards_view") is None

    def test_template_derived_from_a_derived_template(self, portal, theme):
        html = render(portal.products, "big_cards_view")
        assert '<div class="card big">Card Chair<i>themed</i></div>' in html

    def test_macros(self, portal):
        assert '<div class="card">Card Chair</div>' in render(portal.products, "teaser_view")

    def test_viewlet(self, portal):
        html = render(portal.products, "listing_view")
        assert html.count('id="small-logo"') == 1
        assert html.count('id="portal-logo"') == 1


def test_form_widget(portal, shop):
    html = render(portal.products.chair, "edit")
    assert '<small class="shop-hint">Hint for form.widgets.IDublinCore.title</small>' in html


def test_error_in_a_patch_points_to_the_woven_source(portal, request_):
    alsoProvides(request_, IBrokenLayer)
    with pytest.raises(ZeroDivisionError, match=r"main_template.pt \(woven\)"):
        render(portal.products.chair, "document_view")

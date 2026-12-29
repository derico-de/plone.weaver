"""Patches in published requests, and the overview page."""

from urllib.parse import urlencode

import pytest
import transaction
from zope.component import getGlobalSiteManager
from zope.component import getUtility
from zope.pagetemplate.interfaces import IPageTemplateEngine

from plone.app.testing import SITE_OWNER_NAME
from plone.app.testing import SITE_OWNER_PASSWORD
from plone.browserlayer.utils import register_layer
from plone.browserlayer.utils import unregister_layer
from plone.testing.zope import Browser
from plone.weaver.engine import WeavingProgram
from plone.weaver.interfaces import IProblem
from plone.weaver.metaconfigure import resolve_template
from plone.weaver.problems import Problem
from plone.weaver.tests.addon.interfaces import IShopLayer


MAIN_TEMPLATE, _override = resolve_template("Products.CMFPlone:main_template")


@pytest.fixture
def portal(functional):
    return functional["portal"]


@pytest.fixture
def browser(functional):
    browser = Browser(functional["app"])
    browser.handleErrors = False
    return browser


@pytest.fixture
def manager(browser):
    browser.addHeader("Authorization", f"Basic {SITE_OWNER_NAME}:{SITE_OWNER_PASSWORD}")
    return browser


def install_shop():
    register_layer(IShopLayer, name="shop")
    transaction.commit()


def test_engine_is_active(portal):
    assert getUtility(IPageTemplateEngine) is WeavingProgram


def test_patches_come_and_go_with_the_addon_of_the_site(portal, browser):
    browser.open(portal.absolute_url())
    assert 'id="basket"' not in browser.contents

    install_shop()
    browser.open(portal.absolute_url())
    assert 'id="basket"' in browser.contents

    unregister_layer("shop")
    transaction.commit()
    browser.open(portal.absolute_url())
    assert 'id="basket"' not in browser.contents


def test_viewlet_whose_zcml_names_the_template(portal, manager):
    portal.setSubject(("oak", "seat"))
    install_shop()
    manager.open(portal.absolute_url())
    assert '<p id="shop-keywords">2 keywords</p>' in manager.contents
    assert "keywords-viewlet" in manager.contents


def test_page_without_a_view_class(portal, manager):
    manager.open(f"{portal.absolute_url()}/@@cart_view")
    assert "<p>Cart for Plone site</p>" in manager.contents


def test_page_requires_its_permission(portal, browser):
    browser.handleErrors = True
    browser.open(f"{portal.absolute_url()}/@@cart_view")
    assert "<p>Cart for Plone site</p>" not in browser.contents


class TestOverview:
    def test_is_for_managers(self, portal, browser):
        browser.handleErrors = True
        browser.open(f"{portal.absolute_url()}/@@weaver-overview")
        assert "Patched templates" not in browser.contents

    def test_shows_which_patches_are_active(self, portal, manager):
        install_shop()
        manager.open(f"{portal.absolute_url()}/@@weaver-overview")
        rows = {
            row.split("</td>")[0].split(">")[-1]: "yes" in row
            for row in manager.contents.split("<tr>")
            if "</td>" in row
        }
        assert rows["shop.basket"]
        assert not rows["theme.main"]

    def test_shows_the_woven_source(self, portal, manager):
        install_shop()
        query = urlencode({"template": MAIN_TEMPLATE})
        manager.open(f"{portal.absolute_url()}/@@weaver-overview?{query}")
        assert "&lt;!--! shop.basket --&gt;" in manager.contents
        assert "theme-footer" not in manager.contents

    def test_shows_the_skipped_patches(self, portal, manager):
        manager.open(f"{portal.absolute_url()}/@@weaver-overview")
        assert 'id="problems"' not in manager.contents

        problem = Problem("shop.broken", "shop.xml", "shop.broken needs <xpath>")
        registry = getGlobalSiteManager()
        registry.registerUtility(problem, IProblem, name="broken")
        try:
            manager.open(f"{portal.absolute_url()}/@@weaver-overview")
        finally:
            registry.unregisterUtility(problem, IProblem, name="broken")
        assert "<li>shop.broken needs &lt;xpath&gt;</li>" in manager.contents

    def test_shows_no_other_file(self, portal, manager):
        query = urlencode({"template": "/etc/passwd"})
        manager.open(f"{portal.absolute_url()}/@@weaver-overview?{query}")
        assert 'id="source"' not in manager.contents

    def test_is_translated(self, portal, manager):
        manager.addHeader("Accept-Language", "de")
        portal.portal_registry["plone.available_languages"] = ["en", "de"]
        portal.portal_registry["plone.use_request_negotiation"] = True
        transaction.commit()
        manager.open(f"{portal.absolute_url()}/@@weaver-overview")
        assert "Angepasste Templates" in manager.contents
        assert "Patched templates" not in manager.contents

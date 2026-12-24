"""Patches on a site where z3c.jbot replaces the template of the logo viewlet."""

import re

import pytest
from zope.interface import alsoProvides

from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID
from plone.weaver.metaconfigure import resolve_template
from plone.weaver.tests.addon.interfaces import IJbotLayer
from plone.weaver.tests.addon.interfaces import IShopLayer


@pytest.fixture
def logo(jbot):
    """Render the front page and return the logo with what follows it."""

    def logo(*layers, element_id="portal-logo"):
        alsoProvides(jbot["request"], *layers)
        html = jbot["portal"].restrictedTraverse("listing_view")()
        return re.search(rf'<a[^>]*id="{element_id}".*?</a>(<span.*?</span>)?', html, re.S).group(0)

    return logo


def test_override_alone(logo):
    assert "from-jbot" in logo(IJbotLayer)


def test_patch_alone(logo):
    html = logo(IShopLayer)
    assert "from-jbot" not in html
    assert "shop-logo" in html


def test_patch_applies_to_the_override(logo):
    html = logo(IJbotLayer, IShopLayer)
    assert "from-jbot" in html
    assert 'class="shop-logo"' in html
    assert '<span id="shop-name">' in html


def test_derived_template_inherits_from_the_override(logo):
    assert "from-jbot" in logo(IJbotLayer, element_id="small-logo")


def test_derived_template_without_the_override(logo):
    assert "from-jbot" not in logo(element_id="small-logo")


def test_overview_shows_the_override(jbot):
    path, override_name = resolve_template("plone.app.layout:viewlets/logo.pt")
    setRoles(jbot["portal"], TEST_USER_ID, ["Manager"])
    request = jbot["request"]
    alsoProvides(request, IJbotLayer, IShopLayer)
    request.form["template"] = path
    view = jbot["portal"].restrictedTraverse("weaver-overview")
    shown = {template["name"]: template["override"] for template in view.templates()}
    assert shown[path].endswith(f"/jbot/{override_name}")
    assert any("from-jbot" in line for _number, line in view.woven()["lines"])

"""Templates that Plone reads again in every request, such as prefs_main_template."""

from pathlib import Path

import pytest
from Products.PageTemplates.Expressions import getTrustedEngine
from zope.interface import alsoProvides

from plone.weaver import engine
from plone.weaver.engine import WeavingProgram
from plone.weaver.metaconfigure import resolve_template
from plone.weaver.tests.addon.interfaces import IShopLayer
from plone.weaver.tests.addon.interfaces import IThemeLayer


MAIN_TEMPLATE, _override = resolve_template("Products.CMFPlone:main_template")
STOCK = Path(MAIN_TEMPLATE).read_text()


@pytest.fixture
def request_(integration):
    alsoProvides(integration["request"], IShopLayer)
    return integration["request"]


@pytest.fixture
def woven(monkeypatch):
    """The texts that are woven from now on."""
    texts = []
    weave = engine.weave

    def spy(text, patches):
        texts.append(text)
        return weave(text, patches)

    monkeypatch.setattr(engine, "weave", spy)
    return texts


def new_variant(text=STOCK):
    """Read the template again and return the program for the current request."""
    program, _macros = WeavingProgram.cook(MAIN_TEMPLATE, text, getTrustedEngine(), "text/html")
    return program.variant()[0]


def test_is_woven_once(request_, woven):
    first = new_variant()
    woven.clear()
    assert new_variant() is first
    assert woven == []


def test_changed_text_is_woven_again(request_):
    new_variant()
    edited = STOCK.replace("</body>", '<p id="edited"></p></body>')
    assert 'id="edited"' in new_variant(edited).template.body


def test_other_patches_are_woven_again(request_):
    assert "theme-footer" not in new_variant().template.body
    alsoProvides(request_, IThemeLayer)
    assert "theme-footer" in new_variant().template.body


def test_startup_check_does_not_leave_a_strict_program(request_):
    assert not new_variant().template.strict

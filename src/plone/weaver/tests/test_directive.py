import logging
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from Products.PageTemplates.engine import ZtPageTemplate
from z3c.jbot.manager import DEPRECATED_TEMPLATES_DICT
from zope.component.hooks import site
from zope.configuration import xmlconfig
from zope.configuration.config import ConfigurationConflictError
from zope.configuration.config import ConfigurationExecutionError
from zope.configuration.exceptions import ConfigurationError
from zope.interface import alsoProvides
from zope.interface import Interface

from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID
from plone.weaver.engine import all_patches
from plone.weaver.engine import template_file
from plone.weaver.engine import template_names
from plone.weaver.engine import weave
from plone.weaver.interfaces import IPatch
from plone.weaver.metaconfigure import resolve_template
from plone.weaver.patch import read_template
from plone.weaver.problems import reported_problems
from plone.weaver.tests.addon.interfaces import IThemeLayer


CART = "plone.weaver.tests.addon:cart"
CART_PATH, CART_OVERRIDE = resolve_template(CART)
MISSING_TARGET = '<xpath expr="//nothing" position="replace"></xpath>'
AFTER = '<xpath expr="//div[@id=\'cart\']" position="inside"><b>{}</b></xpath>'


@pytest.fixture
def load(component_registry, tmp_path):
    """Register weave files the way an add-on does, all in one ZCML run."""

    def load(*files, overrides="", zcml="", context=None):
        def directive(name, content):
            (tmp_path / name).write_text(content)
            return f'<plone:weave file="{tmp_path / name}" />'

        weaves = [directive(f"{i}.xml", content) for i, content in enumerate(files)]
        root = (
            '<configure xmlns="http://namespaces.zope.org/zope"'
            ' xmlns:plone="http://namespaces.plone.org/plone">{}</configure>'
        )
        if overrides:
            (tmp_path / "configure.zcml").write_text(root.format("".join(weaves)))
            (tmp_path / "overrides.zcml").write_text(root.format(directive("o.xml", overrides)))
            weaves = [
                f'<include file="{tmp_path / "configure.zcml"}" />',
                f'<includeOverrides file="{tmp_path / "overrides.zcml"}" />',
            ]
        meta = '<include package="plone.weaver" file="meta.zcml" />'
        return xmlconfig.string(root.format(meta + zcml + "".join(weaves)), context=context)

    return load


def templates(*records):
    return f"<templates>{''.join(records)}</templates>"


def record(patch_id, body=None, inherit=CART, **attributes):
    extra = "".join(f' {name}="{value}"' for name, value in attributes.items())
    body = AFTER.format(patch_id) if body is None else body
    return f'<template id="{patch_id}" inherit="{inherit}"{extra}>{body}</template>'


def woven(template):
    return weave(read_template(template_file(template)), all_patches((template,)))


def applied():
    return [patch.id for patch in all_patches((CART_PATH,))]


def test_template_is_resolved_once_per_zcml_run(load):
    with patch("plone.weaver.metaconfigure.resolve_template", wraps=resolve_template) as resolve:
        context = load(
            templates(record("a"), record("b")),
            templates(record("c")),
            overrides=templates(record("c")),
        )
        resolve.assert_called_once_with(CART)
        assert applied() == ["a", "b", "c"]

        resolve.reset_mock()
        load(templates(record("d")), context=context)
        resolve.assert_called_once_with(CART)


def test_package_is_searched_for_templates_once_per_zcml_run(load):
    load(templates(record("earlier.run")))
    first = '<xpath expr="/*/*[1]" position="before"><b>first</b></xpath>'
    with patch.object(Path, "rglob", autospec=True, side_effect=Path.rglob) as search:
        load(
            templates(record("a"), record("b", first, inherit="plone.weaver.tests.addon:teaser")),
            templates(record("c", first, inherit="plone.weaver.tests.addon:page")),
        )
    assert search.call_count == 1


def test_startup_check_compiles_a_woven_template_once(load):
    with patch.object(
        ZtPageTemplate, "cook", autospec=True, side_effect=ZtPageTemplate.cook
    ) as cook:
        load(templates(record("a")))
    assert ["<b>a</b>" in call.args[1] for call in cook.call_args_list].count(True) == 1


def test_order_does_not_change_with_the_load_order(load):
    load(templates(record("c")), templates(record("a")), templates(record("b")))
    assert applied() == ["a", "b", "c"]


def test_depends_comes_first(load):
    load(templates(record("a", depends="c")), templates(record("b"), record("c")))
    assert applied() == ["b", "c", "a"]


def test_dependent_patch_can_change_what_the_other_one_added(load):
    change = '<xpath expr="//b" position="attributes"><attribute name="class">x</attribute></xpath>'
    load(templates(record("a", change, depends="z"), record("z")))
    assert '<b class="x">z</b>' in woven(CART_PATH)


def test_override_replaces_the_patch_with_the_same_id(load):
    stale = '<xpath expr="//nothing" position="replace"></xpath>'
    load(templates(record("a", stale)), overrides=templates(record("a", AFTER.format("new"))))
    assert "<b>new</b>" in woven(CART_PATH)


def test_css_selector_in_place_of_xpath(load):
    change = '<xpath css:expr="#cart > ul" position="after"><b>css</b></xpath>'
    load(templates(record("a", change)))
    assert re.search("</ul><!--! a --><b>css</b>", woven(CART_PATH))


MISTAKES = [
    ("<p></p>", "root element has to be <templates>"),
    ("<templates><p></p></templates>", "<p> is not allowed here"),
    (templates('<template id="a"></template>'), "<template> needs inherit"),
    (templates(record("a b")), "is not a dotted name"),
    (templates(record("a", "")), "there is no <xpath> element"),
    (templates(record("a", position="top")), "does not know position"),
    (templates(record("a", mode="copy")), "mode 'copy' is not one of extension, primary"),
    (templates(record("a", mode="primary", depends="b")), "no meaning with mode primary"),
    (templates(record("a", inherit="b")), "no template with mode primary and the id 'b'"),
    (
        templates(record("a", inherit="b"), record("b")),
        "no template with mode primary and the id 'b'",
    ),
    (
        templates(
            record("a", inherit="b", mode="primary"), record("b", inherit="a", mode="primary")
        ),
        "inherit from each other: [ab], [ab]",
    ),
    (templates(record("a", '<xpath expr="//p"></xpath>')), "<xpath> needs position"),
    (templates(record("a", '<xpath expr="//p" position="top"></xpath>')), "'top' is not one"),
    (templates(record("a", '<xpath position="after"></xpath>')), "either expr or css:expr"),
    (
        templates(record("a", '<xpath expr="//p" css:expr="p" position="after"></xpath>')),
        "either expr or css:expr",
    ),
    (
        templates(record("a", '<xpath expr="//p" position="attributes"></xpath>')),
        "there is no <attribute>",
    ),
    (
        templates(record("a", '<xpath expr="//div" position="after"><p>x</xpath>')),
        "<p> has no closing tag",
    ),
    (templates(record("a", inherit="no.such.package:x")), "no package 'no.such.package'"),
    (templates(record("a", inherit="plone.weaver:nothing")), "no such template"),
    (templates(record("a", inherit="plone.weaver.tests.addon:car*")), "no such template"),
    (
        templates(record("a", inherit="plone.weaver.tests.addon:twice")),
        "ambiguous, use one of .*templates/other/twice.pt, .*templates/twice.pt",
    ),
    (templates(record("a", depends="missing")), "missing or circular depends.*: a"),
    (
        templates(record("a", depends="b"), record("b", depends="a")),
        "missing or circular depends.*: a, b",
    ),
    (
        templates(record("a", '<xpath expr="//div[@id=\'gone\']" position="replace"></xpath>')),
        "Patch a .*0.xml.* does not fit .*cart.pt.*matches 0 elements.*@id='cart'",
    ),
    (
        templates(
            record(
                "a",
                '<xpath expr="//ul" position="after"><p tal:content="python:1 +"></p></xpath>',
            )
        ),
        "Patch a .*0.xml.* makes .*cart.pt invalid",
    ),
    (
        templates(
            record("a", '<xpath expr="//ul" position="after"><p tal:repeat="x"></p></xpath>')
        ),
        "Patch a .*0.xml.* makes .*cart.pt invalid",
    ),
    (templates(record("a"), record("a")), "Conflicting configuration actions|conflict"),
]


@pytest.mark.parametrize("content, message", MISTAKES)
def test_mistakes_stop_the_startup(load, content, message):
    with pytest.raises(Exception, match=f"(?s){message}"):
        load(content)


@pytest.fixture
def skip_broken(monkeypatch):
    monkeypatch.setenv("PLONE_WEAVER_SKIP_BROKEN", "true")


def errors():
    return {problem.id: problem.error for problem in reported_problems()}


@pytest.mark.parametrize("content", [content for content, _message in MISTAKES])
def test_mistakes_are_skipped_on_request(load, skip_broken, caplog, content):
    load(content, templates(record("healthy")))
    assert "<b>healthy</b>" in woven(CART_PATH)
    assert errors()
    assert all(error in caplog.text for error in errors().values())


@pytest.mark.parametrize("value", ["", "0", "false"])
def test_option_can_be_switched_off(load, monkeypatch, value):
    monkeypatch.setenv("PLONE_WEAVER_SKIP_BROKEN", value)
    with pytest.raises(ConfigurationExecutionError):
        load(templates(record("a", MISSING_TARGET)))


def test_missing_weave_file_is_skipped(load, skip_broken, tmp_path):
    missing = tmp_path / "missing.xml"
    load(templates(record("healthy")), zcml=f'<plone:weave file="{missing}" />')
    assert applied() == ["healthy"]
    assert str(missing) in errors()[""]


def test_missing_layer_is_skipped(load, skip_broken):
    load(templates(record("a", layer="plone.weaver.interfaces.INothing"), record("healthy")))
    assert applied() == ["healthy"]
    assert "INothing" in errors()["a"]


def test_other_patches_of_the_same_weave_file_stay(load, skip_broken):
    unreadable = '<xpath expr="//ul"></xpath>'
    load(templates(record("a", unreadable), record("b", MISSING_TARGET), record("c")))
    assert applied() == ["c"]
    assert "<xpath> needs position" in errors()["a"]
    assert "matches 0 elements" in errors()["b"]


def test_first_patch_with_an_id_is_kept(load, skip_broken):
    load(templates(record("a"), record("a", AFTER.format("second")), record("a", "")))
    assert "<b>a</b>" in woven(CART_PATH)
    assert "second" not in woven(CART_PATH)
    assert len(reported_problems()) == 2


@pytest.mark.parametrize("order", [("base", "a.needs.base"), ("a.needs.base", "base")])
def test_patches_that_need_a_broken_patch_are_skipped(load, skip_broken, order):
    records = {
        "base": record("base", MISSING_TARGET),
        "a.needs.base": record("a.needs.base", depends="base"),
    }
    load(templates(*(records[patch_id] for patch_id in order), record("healthy")))
    assert applied() == ["healthy"]
    assert set(errors()) == {"base", "a.needs.base"}


def test_missing_dependency_is_named(load, skip_broken):
    load(templates(record("a", depends="gone"), record("healthy")))
    assert "missing or circular depends: gone" in errors()["a"]


def test_derived_templates_and_pages_of_a_broken_patch_are_reported(load, skip_broken):
    load(
        templates(
            record("cards", MISSING_TARGET, mode="primary"),
            record("cards.more", inherit="cards", mode="primary"),
            record("cards.extension", inherit="cards.more"),
            record("healthy"),
        ),
        zcml='<plone:weaverPage name="cart" template="cards" permission="zope.Public" />',
    )
    assert applied() == ["healthy"]
    assert set(errors()) == {"cards", "cards.more", "cards.extension", "cart"}


@pytest.mark.parametrize("broken", [MISSING_TARGET, ""])
def test_override_repairs_a_broken_patch(load, skip_broken, broken):
    load(templates(record("a", broken)), overrides=templates(record("a", AFTER.format("new"))))
    assert "<b>new</b>" in woven(CART_PATH)
    assert not reported_problems()


def test_id_used_in_two_weave_files_is_reported(load, skip_broken, tmp_path):
    load(templates(record("a")), templates(record("a", AFTER.format("second")), record("b")))
    assert applied() == ["a", "b"]
    assert "second" not in woven(CART_PATH)
    assert str(tmp_path / "1.xml") in errors()["a"]
    assert f"already used in {tmp_path / '0.xml'}" in errors()["a"]


def test_readable_patch_is_preferred_to_a_broken_one_with_its_id(load, skip_broken):
    load(templates(record("a", "")), templates(record("a")))
    assert applied() == ["a"]
    assert "there is no <xpath> element" in errors()["a"]


@pytest.fixture
def load_files(component_registry, tmp_path):
    """Load ZCML files that include each other. A weave file adds its own name to the cart."""

    def load_files(**files):
        for name, directives in files.items():
            (tmp_path / f"{name}.xml").write_text(templates(record("a", AFTER.format(name))))
            weave_file = f'<plone:weave file="{tmp_path / name}.xml" />'
            (tmp_path / f"{name}.zcml").write_text(
                '<configure xmlns="http://namespaces.zope.org/zope"'
                ' xmlns:plone="http://namespaces.plone.org/plone">'
                f"{directives.replace('WEAVE', weave_file)}</configure>"
            )
        context = xmlconfig.string(
            '<configure xmlns="http://namespaces.zope.org/zope">'
            '<include package="plone.weaver" file="meta.zcml" /></configure>'
        )
        xmlconfig.file(str(tmp_path / "site.zcml"), context=context)
        return re.findall("<b>(.*?)</b>", woven(CART_PATH))

    return load_files


INCLUDE_ADDONS = '<include file="one.zcml" /><include file="two.zcml" />'
OVERRIDE_ADDONS = '<includeOverrides file="one.zcml" /><includeOverrides file="two.zcml" />'


@pytest.mark.parametrize(
    "files, used, conflicts",
    [
        ({"site": INCLUDE_ADDONS, "one": "WEAVE", "two": "WEAVE"}, "one", True),
        ({"site": f"{INCLUDE_ADDONS} WEAVE", "one": "WEAVE", "two": "WEAVE"}, "site", False),
        ({"site": OVERRIDE_ADDONS, "one": "WEAVE", "two": "WEAVE"}, "one", True),
        (
            {
                "site": '<include file="one.zcml" /><includeOverrides file="two.zcml" />',
                "one": "WEAVE",
                "two": "WEAVE",
            },
            "two",
            False,
        ),
        (
            {
                "site": '<includeOverrides file="one.zcml" />',
                "one": '<include file="two.zcml" /> WEAVE',
                "two": "WEAVE",
            },
            "one",
            False,
        ),
        (
            {"site": 'WEAVE <includeOverrides file="one.zcml" />', "one": "WEAVE"},
            "site",
            True,
        ),
    ],
)
def test_same_id_is_resolved_like_zcml_does(load_files, monkeypatch, files, used, conflicts):
    monkeypatch.setenv("PLONE_WEAVER_SKIP_BROKEN", "true")
    assert load_files(**files) == [used]
    assert bool(reported_problems()) == conflicts

    monkeypatch.delenv("PLONE_WEAVER_SKIP_BROKEN")
    if conflicts:
        with pytest.raises(ConfigurationConflictError):
            load_files(**files)
    else:
        assert load_files(**files) == [used]


def test_page_with_an_attribute_is_skipped(load, skip_broken):
    page = (
        '<plone:weaverPage name="cart" template="a" attribute="index" permission="zope.Public" />'
    )
    load(templates(record("a", mode="primary")), zcml=page)
    assert "Attribute and template cannot be used together" in errors()["cart"]


def test_patches_without_errors_are_not_reported(load, skip_broken, caplog):
    load(templates(record("a"), record("b", depends="a")))
    assert applied() == ["a", "b"]
    assert not caplog.records


def test_patches_that_exclude_each_other_are_only_a_warning(load, caplog):
    remove = '<xpath expr="//ul" position="replace"></xpath>'
    with caplog.at_level(logging.WARNING, "plone.weaver"):
        load(templates(record("a", remove), record("b", remove)))
    assert f"Not all patches for {CART_PATH} fit together" in caplog.text
    assert "Patch b" in caplog.text


def test_conflict_between_weave_files_is_logged_once(load, caplog):
    remove = '<xpath expr="//ul" position="replace"></xpath>'
    context = load(templates(record("a", remove)), templates(record("b", remove)))
    assert caplog.text.count(f"Not all patches for {CART_PATH} fit together") == 1

    caplog.clear()
    load(templates(record("c", remove)), context=context)
    assert caplog.text.count(f"Not all patches for {CART_PATH} fit together") == 1


@pytest.mark.parametrize("template", ["missing", "extension"])
def test_page_requires_a_primary_template(load, template):
    page = f'<plone:weaverPage name="cart" template="{template}" permission="zope.Public" />'
    message = f"no template with mode primary and the id '{template}'"
    with pytest.raises(ConfigurationExecutionError, match=message):
        load(templates(record("extension")), zcml=page)


def test_page_cannot_publish_an_attribute_instead_of_the_template(load):
    page = (
        '<plone:weaverPage name="cart" template="a" attribute="index" permission="zope.Public" />'
    )
    with pytest.raises(ConfigurationError, match="Attribute and template"):
        load(templates(record("a", mode="primary")), zcml=page)


def test_page_conflicts_with_a_browser_page_of_the_same_name(load):
    pages = """
        <include package="Products.Five.browser" file="meta.zcml" />
        <page xmlns="http://namespaces.zope.org/browser" name="cart"
              class="Products.Five.browser.BrowserView" permission="zope.Public" />
        <plone:weaverPage name="cart" template="a" permission="zope.Public" />
    """
    with pytest.raises(ConfigurationConflictError, match="cart"):
        load(templates(record("a", mode="primary")), zcml=pages)


def test_derived_template_starts_with_the_patches_of_its_parent(load):
    load(
        templates(
            record("a.derived", inherit=CART, mode="primary"),
            record("b.twice", inherit="a.derived", mode="primary"),
            record("c.parent"),
            record("a.extension", inherit="a.derived"),
        )
    )
    assert re.findall("<b>(.*?)</b>", woven(CART_PATH)) == ["c.parent"]
    derived = ["c.parent", "a.derived", "a.extension"]
    assert re.findall("<b>(.*?)</b>", woven("a.derived")) == derived
    assert re.findall("<b>(.*?)</b>", woven("b.twice")) == [*derived, "b.twice"]


def test_patch_that_does_not_fit_a_derived_template_is_a_warning(load, caplog):
    remove = '<xpath expr="//ul" position="replace"></xpath>'
    load(templates(record("a", remove), record("b", remove, mode="primary")))
    assert "Not all patches for b fit together" in caplog.text


@pytest.fixture
def jbot_override(tmp_path):
    """ZCML for a z3c.jbot folder that replaces the cart template."""
    folder = tmp_path / "jbot"
    folder.mkdir()

    def write(content):
        (folder / CART_OVERRIDE).write_text(content)
        return (
            '<include package="z3c.jbot" file="meta.zcml" />'
            f'<jbot xmlns="http://namespaces.zope.org/browser" directory="{folder}" />'
        )

    return write


def test_patch_that_does_not_fit_a_jbot_override_is_a_warning(load, jbot_override, caplog):
    load(templates(record("a")), zcml=jbot_override("<p>Other cart</p>"))
    assert re.search(f"with its z3c.jbot override .*/jbot/{CART_OVERRIDE}", caplog.text)


def test_patch_that_fits_a_jbot_override_logs_nothing(load, jbot_override, caplog):
    load(templates(record("a")), zcml=jbot_override('<div id="cart">Other cart</div>'))
    assert not caplog.records


def test_override_with_the_old_name_of_a_moved_template(monkeypatch):
    monkeypatch.setitem(DEPRECATED_TEMPLATES_DICT, "old.package.cart.pt", CART_OVERRIDE)
    assert CART_OVERRIDE in template_names("/theme/overrides/old.package.cart.pt")


def test_fitting_patches_log_nothing(load, caplog):
    load(templates(record("a"), record("b")))
    assert not caplog.records


def xml_examples(filename, containing=""):
    path = Path(__file__).parents[4] / filename
    text = path.read_text().replace(".interfaces.IMyThemeLayer", IThemeLayer.__identifier__)
    blocks = re.findall(r"```xml\n(.*?)```", text, re.S)
    return [block for block in blocks if containing in block]


@pytest.mark.parametrize("divider_file", ["README.md", "docs/reference/weave-files.md"])
def test_documented_listing_and_card_views(integration, load, component_registry, divider_file):
    (dividers,) = xml_examples(divider_file, "<templates>")
    cards, page = xml_examples("docs/how-to-guides/cards-view.md")
    summary, count = xml_examples("docs/how-to-guides/listing-views.md", "<template ")
    load(dividers, templates(cards, summary, count), zcml=page)
    listing, _ = resolve_template("plone.app.contenttypes:listing")
    assert "mb-3 row border-bottom pb-3" in woven(listing)
    listing_summary, _ = resolve_template("plone.app.contenttypes:listing_summary")
    assert "row mb-3 border-bottom pb-3" in woven(listing_summary)
    derived = woven("my.theme.cards")
    assert '<a class="card-body" href="${item_link}">${item_title}</a>' in derived
    assert "border-bottom" not in derived

    request = integration["request"]
    alsoProvides(request, IThemeLayer)
    portal = integration["portal"]
    with site(portal):
        setRoles(portal, TEST_USER_ID, ["Manager"])
        portal.invokeFactory("Folder", "products")
        folder = portal.products
        folder.invokeFactory("Document", "chair", title="Chair")
        view = component_registry.getMultiAdapter((folder, request), Interface, "cards_view")
        output = view()
        assert f'<a class="card-body" href="{folder.chair.absolute_url()}">Chair</a>' in output
        assert '<p class="batch-size">1</p>' in output


def test_documented_attribute_changes(load, component_registry):
    logo, rounded, remove = xml_examples("docs/reference/positions.md", "portal-logo")
    target = "plone.app.layout:viewlets/logo.pt"
    load(
        templates(
            record("logo", logo + rounded, inherit=target),
            record("remove", remove, inherit=target, depends="logo"),
        )
    )
    path, _ = resolve_template(target)
    source = component_registry.getUtility(IPatch, name="logo").apply(read_template(path))
    assert 'class="my-logo rounded"' in source
    assert "src view/img_src; width string:120" in source
    assert "class=" not in component_registry.getUtility(IPatch, name="remove").apply(source)


def test_tutorial_and_dependent_theme_patch(integration, load):
    (dates,) = xml_examples("docs/tutorials/first-patch.md", "<templates>")
    (theme,) = xml_examples("docs/concepts/patch-order.md", "<template ")
    load(dates, templates(theme))

    portal = integration["portal"]
    with site(portal):
        setRoles(portal, TEST_USER_ID, ["Manager"])
        portal.invokeFactory("Folder", "news")
        folder = portal.news
        folder.invokeFactory("Document", "dated", title="Dated")
        folder.invokeFactory("Document", "undated", title="Undated")
        folder.dated.setEffectiveDate("2026-06-12")
        view = folder.restrictedTraverse("@@listing_view")
        date = view.toLocalizedTime(folder.dated.effective_date)
        output = view()
        assert "Undated" in output
        assert output.count('class="publication-date"') == 1
        assert f'<div class="publication-date">{date}</div>' in output
        alsoProvides(integration["request"], IThemeLayer)
        assert view().count(f'<div class="publication-date text-body-secondary">{date}</div>') == 1

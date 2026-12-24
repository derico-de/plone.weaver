import logging
import re
from pathlib import Path

import pytest
from zope.configuration import xmlconfig

from plone.weaver.engine import patches_for
from plone.weaver.engine import weave
from plone.weaver.metaconfigure import resolve_template
from plone.weaver.patch import read_template
from plone.weaver.tests.addon.interfaces import IShopLayer


CART = "plone.weaver.tests.addon:cart"
AFTER = '<xpath expr="//div[@id=\'cart\']" position="inside"><b>{}</b></xpath>'


@pytest.fixture
def load(component_registry, tmp_path):
    """Register weave files the way an add-on does, all in one ZCML run."""

    def load(*files, overrides=""):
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
        xmlconfig.string(root.format(meta + "".join(weaves)))

    return load


def templates(*records):
    return f"<templates>{''.join(records)}</templates>"


def record(patch_id, body=None, inherit=CART, **attributes):
    extra = "".join(f' {name}="{value}"' for name, value in attributes.items())
    body = AFTER.format(patch_id) if body is None else body
    return f'<template id="{patch_id}" inherit="{inherit}"{extra}>{body}</template>'


def applied():
    return [patch.id for patch in patches_for(resolve_template(CART))]


def test_order_does_not_change_with_the_load_order(load):
    load(templates(record("c")), templates(record("a")), templates(record("b")))
    assert applied() == ["a", "b", "c"]


def test_depends_comes_first(load):
    load(templates(record("a", depends="c")), templates(record("b"), record("c")))
    assert applied() == ["b", "c", "a"]


def test_dependent_patch_can_change_what_the_other_one_added(load):
    change = '<xpath expr="//b" position="attributes"><attribute name="class">x</attribute></xpath>'
    load(templates(record("a", change, depends="z"), record("z")))
    path = resolve_template(CART)
    assert '<b class="x">z</b>' in weave(read_template(path), patches_for(path))


def test_override_replaces_the_patch_with_the_same_id(load):
    stale = '<xpath expr="//nothing" position="replace"></xpath>'
    load(templates(record("a", stale)), overrides=templates(record("a", AFTER.format("new"))))
    path = resolve_template(CART)
    assert "<b>new</b>" in weave(read_template(path), patches_for(path))


@pytest.mark.parametrize(
    "content, message",
    [
        ("<p></p>", "root element has to be <templates>"),
        ("<templates><p></p></templates>", "<p> is not allowed here"),
        (templates('<template id="a"></template>'), "<template> needs inherit"),
        (templates(record("a b")), "is not a dotted name"),
        (templates(record("a", "")), "there is no <xpath> element"),
        (templates(record("a", mode="primary")), "does not know mode"),
        (templates(record("a", '<xpath expr="//p"></xpath>')), "<xpath> needs position"),
        (templates(record("a", '<xpath expr="//p" position="top"></xpath>')), "'top' is not one"),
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
        (templates(record("a"), record("a")), "Conflicting configuration actions|conflict"),
    ],
)
def test_mistakes_stop_the_startup(load, content, message):
    with pytest.raises(Exception, match=f"(?s){message}"):
        load(content)


def test_patches_that_exclude_each_other_are_only_a_warning(load, caplog):
    remove = '<xpath expr="//ul" position="replace"></xpath>'
    with caplog.at_level(logging.WARNING, "plone.weaver"):
        load(templates(record("a", remove), record("b", remove)))
    assert "do not fit together" in caplog.text
    assert "Patch b" in caplog.text


def test_fitting_patches_log_nothing(load, caplog):
    load(templates(record("a"), record("b")))
    assert not caplog.records


def test_examples_in_the_readme(load):
    readme = Path(__file__).parents[4] / "README.md"
    blocks = re.findall(r"```xml\n(.*?)```", readme.read_text(), re.S)
    basket = next(block for block in blocks if block.startswith("<templates>"))
    logo = next(block for block in blocks if block.startswith("<xpath"))
    load(
        basket.replace(".interfaces.IMyShopLayer", IShopLayer.__identifier__),
        templates(record("logo", logo, inherit="plone.app.layout:viewlets/logo.pt")),
    )

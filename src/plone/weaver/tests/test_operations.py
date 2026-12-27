import re
import sysconfig
from pathlib import Path

import pytest

from plone.weaver.interfaces import WeaveError
from plone.weaver.markup import TemplateSource
from plone.weaver.patch import AttributeChange
from plone.weaver.patch import Operation
from plone.weaver.patch import read_template


SOURCE = '<div id="a" class="b"><p>x</p><br/><input name="q" type=text checked></div>'


def apply(expression, position, payload="", changes=(), source=SOURCE):
    return re.sub("<!--!.*?-->", "", _apply(expression, position, payload, changes, source))


def _apply(expression, position, payload="", changes=(), source=SOURCE):
    return Operation(expression, position, payload, changes).apply(source, "test")


@pytest.mark.parametrize(
    "position, expected",
    [
        ("before", SOURCE.replace("<p>", "NEW<p>")),
        ("after", SOURCE.replace("</p>", "</p>NEW")),
        ("inside", SOURCE.replace("</p>", "NEW</p>")),
        ("replace", SOURCE.replace("<p>x</p>", "NEW")),
    ],
)
def test_positions(position, expected):
    assert apply("//p", position, "NEW") == expected


def test_origin_is_noted_in_the_source():
    assert "<!--! test -->NEW<!--! /test -->" in _apply("//p", "after", "NEW")


@pytest.mark.parametrize(
    "expression, change, expected",
    [
        ("//div", AttributeChange("class", "c"), '<div id="a" class="c">'),
        ("//div", AttributeChange("class", add="c"), '<div id="a" class="b c">'),
        ("//div", AttributeChange("class"), '<div id="a">'),
        ("//div", AttributeChange("title", "t"), '<div title="t" id="a" class="b">'),
        ("//div", AttributeChange("title", add="t"), '<div title="t" id="a" class="b">'),
        ("//div", AttributeChange("title", 'say "t"'), 'title="say &quot;t&quot;"'),
        ("//div", AttributeChange("class", add="d e", separator="; "), 'class="b; d e"'),
        (
            "//p",
            AttributeChange("tal:attributes", add="id x", separator="; "),
            '<p tal:attributes="id x">',
        ),
        ("//input", AttributeChange("type", "url"), '<input name="q" type="url" checked>'),
        ("//input", AttributeChange("checked"), '<input name="q" type=text>'),
        ("//br", AttributeChange("class", "c"), '<br class="c"/>'),
    ],
)
def test_attributes(expression, change, expected):
    assert expected in apply(expression, "attributes", changes=(change,))


@pytest.mark.parametrize(
    "current, expected",
    [
        ("a b", "a b; id x"),
        ("a b;\n  ", "a b; id x"),
        ("a string:b;;", "a string:b;;; id x"),
    ],
)
def test_adding_after_a_trailing_separator(current, expected):
    change = AttributeChange("tal:attributes", add="id x", separator="; ")
    assert change.new_value(current) == expected


def test_several_attributes_in_one_operation():
    changes = (AttributeChange("id"), AttributeChange("lang", "de"), AttributeChange("class", "z"))
    assert '<div lang="de" class="z">' in apply("//div", "attributes", changes=changes)


@pytest.mark.parametrize(
    "expression",
    [
        "//*[@id='a']",
        "//div[hasclass('x')]",
        "//div[hasclass('x', 'y')]",
        "//div[p]",
        "//p/..",
        "//*[@metal:define-slot='s']/div",
        "//metal:block/div",
        "//*[@tal:condition='view/x']",
        "//tal:any/preceding-sibling::div",
    ],
)
def test_xpath_finds_the_element(expression):
    source = (
        '<metal:block define-slot="s">'
        '<div id="a" class="x y" tal:condition="view/x"><p></p></div><tal:any />'
        "</metal:block>"
    )
    assert "</div>NEW" in apply(expression, "after", "NEW", source=source)


@pytest.mark.parametrize(
    "selector",
    [
        "#a",
        "div.x.y",
        "[metal|define-slot='s'] > div",
        "metal|block > div",
        "[tal|condition='view/x']",
        "metal|block > :first-child",
        "#gone, #a",
    ],
)
def test_css_selector_finds_the_element(selector):
    source = (
        '<metal:block define-slot="s">'
        '<div id="a" class="x y" tal:condition="view/x"><p></p></div><tal:any />'
        "</metal:block>"
    )
    operation = Operation(selector, "after", "NEW", is_css=True)
    assert "</div><!--! test -->NEW" in operation.apply(source, "test")


@pytest.mark.parametrize(
    "selector, message",
    [
        ("p.gone", r"^p\.gone matches 0 elements"),
        ("div, p", "^div, p matches 2 elements"),
        ("p[", "invalid CSS selector 'p\\['"),
        ("p::before", "invalid CSS selector 'p::before'"),
        ("foo|p", "Undefined namespace prefix"),
    ],
)
def test_css_selector_that_does_not_fit(selector, message):
    with pytest.raises(WeaveError, match=message):
        Operation(selector, "after", "NEW", is_css=True).apply(SOURCE, "test")


@pytest.mark.parametrize(
    "expression, position, message",
    [
        ("//b", "after", r"matches 0 elements.*@id='a', @name='q'"),
        ("//div | //p", "after", "matches 2 elements"),
        ("count(//p)", "after", "has to select an element"),
        ("//br", "inside", "has no inside"),
        ("//input", "inside", "has no inside"),
        ("//p[", "after", "invalid XPath"),
        ("//foo:p", "after", "Undefined namespace prefix"),
    ],
)
def test_expression_that_does_not_fit(expression, position, message):
    with pytest.raises(WeaveError, match=message):
        apply(expression, position, "NEW")


def test_unclosed_element_has_no_end():
    with pytest.raises(WeaveError, match="<li> has no closing tag"):
        apply("//li", "after", "NEW", source="<ul><li>one</ul>")


def test_offsets_are_right_for_every_installed_template():
    checked = 0
    for path in Path(sysconfig.get_path("purelib")).rglob("*.pt"):
        if {"tests", "testing"} & set(path.parts):
            continue
        text = read_template(path)
        for element in TemplateSource(text).elements():
            checked += 1
            assert text.startswith(f"<{element.name}", element.start), path
            assert text[element.content_start - 1] == ">", path
            assert text[element.end - 1] == ">", path
            if element.closed and not element.self_closing:
                assert text.startswith(f"</{element.name}", element.content_end), path
            for name, attribute in element.attributes.items():
                written = text[attribute.start : attribute.end]
                assert written.strip().startswith(name), path
                assert attribute.value in written, path
    assert checked > 5000

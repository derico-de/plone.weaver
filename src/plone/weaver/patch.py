"""Patches: how a weave file is read and how its operations change a template."""

import re
from dataclasses import dataclass
from dataclasses import field
from html import unescape
from pathlib import Path

from chameleon.utils import read_bytes
from lxml import etree
from zope.configuration.exceptions import ConfigurationError
from zope.interface import implementer

from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError
from plone.weaver.markup import compile_xpath
from plone.weaver.markup import css_to_xpath
from plone.weaver.markup import TemplateSource
from plone.weaver.markup import VOID_ELEMENTS


POSITIONS = ("before", "after", "inside", "replace", "attributes")
MODES = ("extension", "primary")
PATCH_ID = re.compile(r"\w+(?:[.-]\w+)*")


@dataclass(frozen=True)
class AttributeChange:
    """Set an attribute, extend it, or remove it when there is nothing to set."""

    name: str
    value: str = ""
    add: str = ""
    separator: str = " "

    def new_value(self, current):
        if not self.add:
            return self.value
        current = _without_trailing(self.separator.strip(), current)
        return f"{current}{self.separator}{self.add}" if current else self.add


@dataclass(frozen=True, eq=False)
class Operation:
    """One ``<xpath>`` element."""

    expression: str
    position: str
    payload: str = ""
    changes: tuple = ()
    is_css: bool = False
    xpath: etree.XPath = field(init=False, repr=False)

    def __post_init__(self):
        xpath = css_to_xpath(self.expression) if self.is_css else self.expression
        object.__setattr__(self, "xpath", compile_xpath(xpath))

    def apply(self, text, patch_id):
        source = TemplateSource(text)
        element = self._find(source)
        if self.position == "attributes":
            return self._change_attributes(text, element)
        start, end = self._span(element)
        # Chameleon drops <!--! --> comments, so the origin never reaches the browser.
        return f"{text[:start]}<!--! {patch_id} -->{self.payload}<!--! /{patch_id} -->{text[end:]}"

    def _find(self, source):
        try:
            found = source.find_all(self.xpath)
        except (etree.XPathError, WeaveError) as error:
            raise WeaveError(f"{self.expression}: {error}") from error
        if len(found) != 1:
            anchors = ", ".join(source.anchors) or "none"
            raise WeaveError(
                f"{self.expression} matches {len(found)} elements instead of one. "
                f"Anchors in this template: {anchors}"
            )
        return found[0]

    def _span(self, element):
        if self.position == "before":
            return element.start, element.start
        if not element.closed and element.name not in VOID_ELEMENTS:
            raise WeaveError(f"{self.expression}: <{element.name}> has no closing tag")
        if self.position == "after":
            return element.end, element.end
        if self.position == "replace":
            return element.start, element.end
        if element.self_closing or not element.closed:
            raise WeaveError(f"{self.expression}: <{element.name}/> has no inside")
        return element.content_end, element.content_end

    def _change_attributes(self, text, element):
        edits = []
        for change in self.changes:
            current = element.attributes.get(change.name)
            value = change.new_value(current.value if current else "")
            escaped = value.replace('"', "&quot;")
            written = f' {change.name}="{escaped}"' if value else ""
            if current:
                edits.append((current.start, current.end, written))
            else:
                edits.append((element.name_end, element.name_end, written))
        for start, end, written in sorted(edits, reverse=True):
            text = text[:start] + written + text[end:]
        return text


@implementer(IPatch)
@dataclass(frozen=True, eq=False)
class Patch:
    """See ``IPatch``."""

    id: str
    mode: str
    template: str
    override_name: str
    layer: object
    depends: tuple
    operations: tuple
    file: str

    def apply(self, text):
        try:
            for operation in self.operations:
                text = operation.apply(text, self.id)
        except WeaveError as error:
            raise WeaveError(
                f"Patch {self.id} ({self.file}) does not fit {self.template}: {error}"
            ) from error
        return text


def _without_trailing(separator, value):
    # Plone ends tal:attributes with ";", and ";;" is an escaped semicolon in TAL.
    stripped = value.rstrip()
    if not separator or not stripped.endswith(separator) or stripped.endswith(separator * 2):
        return value
    return stripped.removesuffix(separator)


def read_template(path):
    return read_bytes(Path(path).read_bytes(), "utf-8")[0]


def read_weave_file(path, resolve_layer, resolve_template, skip=None):
    """Return the patches a weave file declares.

    ``skip`` receives the id and the error of each patch that cannot be read.
    Without it, the first error is raised.
    """
    text = read_template(path)
    try:
        roots = TemplateSource(text).children
        if len(roots) != 1 or roots[0].name != "templates":
            raise WeaveError("the root element has to be <templates>")
        patches = []
        for element in list(_children(roots[0], "template")):
            try:
                patches.append(_read_patch(element, text, path, resolve_layer, resolve_template))
            except (WeaveError, ConfigurationError) as error:
                if skip is None:
                    raise
                patch_id = element.attributes.get("id")
                skip(patch_id.value if patch_id else "", f"{path}: {error}")
        return patches
    except WeaveError as error:
        raise WeaveError(f"{path}: {error}") from error


def _read_patch(element, text, path, resolve_layer, resolve_template):
    attributes = _attributes(
        element, required=("id", "inherit"), optional=("mode", "layer", "depends")
    )
    patch_id = attributes["id"]
    if not PATCH_ID.fullmatch(patch_id):
        raise WeaveError(f"{patch_id!r} is not a dotted name")
    try:
        mode = attributes["mode"] or "extension"
        if mode not in MODES:
            raise WeaveError(f"mode {mode!r} is not one of {', '.join(MODES)}")
        if mode == "primary" and (attributes["layer"] or attributes["depends"]):
            raise WeaveError("layer and depends have no meaning with mode primary")
        operations = tuple(_read_operation(child, text) for child in _children(element, "xpath"))
        if not operations:
            raise WeaveError("there is no <xpath> element")
        template, override_name = resolve_template(attributes["inherit"])
        return Patch(
            id=patch_id,
            mode=mode,
            template=template,
            override_name=override_name,
            layer=resolve_layer(attributes["layer"]) if attributes["layer"] else None,
            depends=tuple(attributes["depends"].split()),
            operations=operations,
            file=str(path),
        )
    except WeaveError as error:
        raise WeaveError(f"template {patch_id}: {error}") from error


def _read_operation(element, text):
    attributes = _attributes(element, required=("position",), optional=("expr", "css:expr"))
    xpath, css, position = attributes["expr"], attributes["css:expr"], attributes["position"]
    if bool(xpath) == bool(css):
        raise WeaveError("<xpath> needs either expr or css:expr")
    expression, is_css = unescape(css or xpath), bool(css)
    if position not in POSITIONS:
        raise WeaveError(
            f"{expression}: position {position!r} is not one of {', '.join(POSITIONS)}"
        )
    if position == "attributes":
        changes = tuple(_read_change(child, text) for child in _children(element, "attribute"))
        if not changes:
            raise WeaveError(f"{expression}: there is no <attribute> element")
        if len({change.name for change in changes}) < len(changes):
            raise WeaveError(f"{expression}: an attribute is changed more than once")
        return Operation(expression, position, changes=changes, is_css=is_css)
    _require_closed(element.children)
    return Operation(expression, position, payload=_content(element, text), is_css=is_css)


def _read_change(element, text):
    attributes = _attributes(element, required=("name",), optional=("add", "separator"))
    value = _content(element, text).strip()
    if value and attributes["add"]:
        raise WeaveError(f"attribute {attributes['name']}: use either add or a new value")
    return AttributeChange(
        attributes["name"], value, attributes["add"], attributes["separator"] or " "
    )


def _content(element, text):
    return text[element.content_start : element.content_end]


def _children(element, name):
    for child in element.children:
        if child.name != name:
            raise WeaveError(f"<{child.name}> is not allowed here, only <{name}>")
        if not child.closed:
            raise WeaveError(f"<{child.name}> has no closing tag")
        yield child


def _require_closed(elements):
    for element in elements:
        if not element.closed and element.name not in VOID_ELEMENTS:
            raise WeaveError(f"<{element.name}> has no closing tag")
        _require_closed(element.children)


def _attributes(element, required, optional=()):
    unknown = set(element.attributes) - {*required, *optional}
    if unknown:
        raise WeaveError(f"<{element.name}> does not know {', '.join(sorted(unknown))}")
    values = {
        name: element.attributes[name].value if name in element.attributes else ""
        for name in (*required, *optional)
    }
    for name in required:
        if not values[name]:
            raise WeaveError(f"<{element.name}> needs {name}")
    return values

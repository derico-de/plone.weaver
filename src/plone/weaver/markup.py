"""Page template source with an element tree that knows its source offsets.

Chameleon's own parser supplies the offsets, so everything Zope can render can
be patched, and the source outside a patch stays as it is, byte for byte.
"""

from dataclasses import dataclass
from functools import cached_property

from chameleon.exc import ParseError
from chameleon.namespaces import I18N_NS
from chameleon.namespaces import META_NS
from chameleon.namespaces import METAL_NS
from chameleon.namespaces import TAL_NS
from chameleon.namespaces import XML_NS
from chameleon.namespaces import XMLNS_NS
from chameleon.parser import ElementParser
from chameleon.tokenize import iter_xml
from cssselect import GenericTranslator
from cssselect import SelectorError
from lxml import etree

from plone.weaver.interfaces import WeaveError


TEMPLATE_NAMESPACES = {"tal": TAL_NS, "metal": METAL_NS, "i18n": I18N_NS, "meta": META_NS}
PARSER_NAMESPACES = {None: XML_NS, "xml": XML_NS, "xmlns": XMLNS_NS, **TEMPLATE_NAMESPACES}
VOID_ELEMENTS = frozenset({
    *("area", "base", "br", "col", "embed", "hr", "img"),
    *("input", "link", "meta", "param", "source", "track", "wbr"),
})
ANCHOR_ATTRIBUTES = (
    "id",
    "name",
    "data-id",
    f"{{{METAL_NS}}}define-slot",
    f"{{{METAL_NS}}}define-macro",
    f"{{{METAL_NS}}}fill-slot",
)


@dataclass(frozen=True)
class SourceAttribute:
    """An attribute as written, with the span that includes its leading space."""

    value: str
    start: int
    end: int


@dataclass(frozen=True, eq=False)
class Element:
    """An element as written: ``<name>`` at ``start``, its content, ``</name>`` to ``end``."""

    name: str
    attributes: dict
    start: int
    name_end: int
    content_start: int
    content_end: int
    end: int
    children: tuple
    closed: bool

    @property
    def self_closing(self):
        return self.closed and self.content_start == self.end


class TemplateSource:
    """Parsed page template source, searchable with XPath."""

    def __init__(self, text):
        self.text = text
        try:
            items = list(ElementParser(iter_xml(text), dict(PARSER_NAMESPACES), False))
        except ParseError as error:
            raise WeaveError(f"cannot parse the template source: {error}") from error
        self._tree = etree.Element("template-source")
        self._elements = {}
        self.children = self._add(self._tree, items)

    def _add(self, parent, items):
        children = []
        for kind, args in items:
            if kind == "element":
                start, end, nested = args
            elif kind == "start_tag":
                start, end, nested = args[0], None, ()
            else:
                continue
            if start["name"].startswith("?"):
                continue
            node = etree.SubElement(parent, _qualified_name(start))
            _copy_attributes(start, node)
            tag_end = _tag_end(start)
            element = Element(
                name=str(start["name"]),
                attributes=_source_attributes(start),
                start=start["prefix"].pos,
                name_end=start["name"].pos + len(start["name"]),
                content_start=tag_end,
                content_end=end["prefix"].pos if end else tag_end,
                end=_tag_end(end) if end else tag_end,
                children=self._add(node, nested),
                closed=kind == "element",
            )
            self._elements[node] = element
            children.append(element)
        return tuple(children)

    def elements(self):
        return self._elements.values()

    def find_all(self, xpath):
        """Return the elements an ``etree.XPath`` selects, in document order."""
        found = xpath(self._tree)
        if not isinstance(found, list):
            raise WeaveError("the expression has to select an element")
        return [self._elements[node] for node in found if node in self._elements]

    @cached_property
    def anchors(self):
        """Predicates that single out an element, for error messages."""
        prefixes = {uri: prefix for prefix, uri in TEMPLATE_NAMESPACES.items()}
        anchors = []
        for node in self._elements:
            for name in ANCHOR_ATTRIBUTES:
                value = node.get(name)
                if value and "$" not in value:
                    qname = etree.QName(name)
                    prefix = f"{prefixes[qname.namespace]}:" if qname.namespace else ""
                    anchors.append(f"@{prefix}{qname.localname}='{value}'")
        return sorted(set(anchors))


def compile_xpath(expression):
    """Compile XPath that knows ``tal:``, ``metal:``, ``i18n:`` and ``hasclass()``."""
    try:
        return etree.XPath(
            expression,
            namespaces=TEMPLATE_NAMESPACES,
            extensions={(None, "hasclass"): _hasclass},
        )
    except etree.XPathSyntaxError as error:
        raise WeaveError(f"invalid XPath {expression!r}: {error}") from error


def css_to_xpath(selector):
    """Translate a CSS selector. ``tal|listing`` in CSS is ``tal:listing`` in XPath."""
    try:
        return GenericTranslator().css_to_xpath(selector, prefix="//")
    except SelectorError as error:
        raise WeaveError(f"invalid CSS selector {selector!r}: {error}") from error


def _hasclass(context, *names):
    classes = context.context_node.get("class", "").split()
    return all(name in classes for name in names)


def _tag_end(tag):
    return tag["suffix"].pos + len(tag["suffix"])


def _qualified_name(tag):
    prefix, separator, local = tag["name"].rpartition(":")
    if separator and prefix in TEMPLATE_NAMESPACES:
        return f"{{{TEMPLATE_NAMESPACES[prefix]}}}{local}"
    return _valid_name(str(tag["name"]).replace(":", "-")) or "unnamed"


def _copy_attributes(tag, node):
    element_prefix = tag["name"].rpartition(":")[0]
    for attribute in tag["attrs"]:
        prefix, separator, local = attribute["name"].rpartition(":")
        # <metal:x define-slot="y"> means the same as <x metal:define-slot="y">.
        namespace = TEMPLATE_NAMESPACES.get(prefix if separator else element_prefix)
        if namespace:
            name = f"{{{namespace}}}{local}"
        else:
            name = _valid_name(str(attribute["name"]).replace(":", "-"))
        if name:
            node.set(name, str(attribute["value"]))


def _valid_name(name):
    try:
        etree.QName(name)
    except ValueError:
        return None
    return name


def _source_attributes(tag):
    attributes = {}
    for attribute in tag["attrs"]:
        name, value = attribute["name"], attribute["value"]
        end = name.pos + len(name)
        if attribute["eq"]:
            end = value.pos + len(value) + len(attribute["quote"])
        attributes[str(name)] = SourceAttribute(str(value), attribute["space"].pos, end)
    return attributes

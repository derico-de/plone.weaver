# Weave files and selectors

A weave file groups patches under a single `<templates>` root.
Each `<template>` is one patch with one or more `<xpath>` operations.
The operation is called `<xpath>` even when its selector is CSS.

```xml
<templates>
  <template id="my.theme.dividers" inherit="plone.app.contenttypes:listing">
    <xpath css:expr="[metal|define-slot='entry'] > article" position="attributes">
      <attribute name="class" add="border-bottom pb-3" />
    </xpath>
  </template>
</templates>
```

This adds two classes to the default listing entry without removing its existing classes.
For a complete installation example, see [the tutorial](../tutorials/first-patch.md).

## `plone:weave`

Register each file in ZCML.
Include `plone.weaver` before using its directives.

```xml
<configure
    xmlns="http://namespaces.zope.org/zope"
    xmlns:plone="http://namespaces.plone.org/plone">

  <include package="plone.weaver" />
  <plone:weave file="weave.xml" />
  <plone:weave file="views/cards.xml" />

</configure>
```

`file` is the only option and is required.
ZCML resolves relative paths from the directory of the registering ZCML file.
Registering multiple files doesn't impose an order on their patches.
Restart Plone after changing a weave file or its registration.

## `template`

| Attribute | Default | Meaning |
| --- | --- | --- |
| `id` | Required | Unique patch ID across all add-ons. In primary mode this is also the new template's ID. |
| `inherit` | Required | Template file or primary ID to start from. See the forms below. |
| `mode` | `extension` | `extension` modifies the target. `primary` derives a separate template. |
| `layer` | All requests | Browser layer interface required on the request. Extensions only. |
| `depends` | None | Whitespace-separated IDs of prerequisite extensions to the same target. Extensions only. |

Use a package prefix for `id`, for example `my.theme.card_grid`.
An ID consists of letters, digits and underscores grouped into one or more parts separated by single dots or hyphens.
Spaces, slashes, colons and empty parts aren't valid.

A layer name can be relative to the ZCML package (`.interfaces.IMyThemeLayer`) or absolute (`my.theme.interfaces.IMyThemeLayer`).
Use an existing browser layer that your add-on registers on the intended sites.
For `depends="my.news.date my.news.author"`, **both** patches must be active.
See [how patches combine](../concepts/patch-order.md) for ordering and overrides.

### Forms of `inherit`

| Form | Example | Resolution |
| --- | --- | --- |
| Short name | `plone.app.contenttypes:listing` | Find a unique `listing.pt` anywhere in the package. |
| Exact path | `plone.app.contenttypes:browser/templates/listing.pt` | Use the file relative to the package directory, including its extension. |
| Primary ID | `my.theme.cards` | Use a template registered with `mode="primary"`. |

Weaver checks for an exact file first.
Only a name without a slash falls back to the recursive search with `.pt` appended.
If multiple files match, the error lists the paths you can use instead.
A primary ID must resolve to a file eventually. Circular inheritance is invalid.

## `xpath`

| Attribute | Requirement | Meaning |
| --- | --- | --- |
| `expr` | One of `expr` or `css:expr` | XPath 1.0 expression. |
| `css:expr` | Instead of `expr` | CSS selector translated to XPath by `cssselect`. |
| `position` | Required, no default | `before`, `after`, `inside`, `replace` or `attributes`. |

Select **exactly one element** per operation.
A selector that finds zero elements, multiple elements, an attribute, or a scalar such as `count(//a)` is not a valid target.
To change two distinct elements, write two operations.
Weaver rejects unknown attributes on `<template>`, `<xpath>` and `<attribute>`.

The body contains template markup or text, except for `position="attributes"`, which takes one or more `<attribute>` elements.
See [positions and attributes](positions.md) for the effect of each operation.

## XPath and CSS equivalents

| XPath (`expr`) | CSS (`css:expr`) |
| --- | --- |
| `//*[@id='portal-logo']/img` | `#portal-logo > img` |
| `//article[hasclass('mb-3', 'row')]` | `article.mb-3.row` |
| `//metal:block[@metal:define-slot='entry']/article` | `metal\|block[metal\|define-slot='entry'] > article` |
| `//*[@metal:define-macro='listitem']` | `[metal\|define-macro='listitem']` |
| `//*[@tal:condition='python:view.show_about']` | `[tal\|condition='python:view.show_about']` |

- `hasclass('mb-3', 'row')` requires **all** the named tokens in the literal `class` attribute, in any order.
  It won't match `row` in `row-cols-2`.
- Weaver knows `tal`, `metal`, `i18n` and `meta`.
  Use `:` in XPath and `|` in CSS. You don't need to declare these prefixes or `css` in the weave file.
- On `<metal:block define-slot="entry">`, select `@metal:define-slot` even though the attribute is written without a prefix.
  When **editing** the attribute, use its literal spelling, `name="define-slot"`.
- Escape special characters in selectors as needed, for example `&lt;` for `<` and `&quot;` for `"`.
  Weaver decodes the selector before evaluating it.

## Choosing a reliable selector

Select by a stable `id`, `name`, `data-id`, slot or macro where possible.
CSS classes tend to change with styling.
XPath also lets you move to a parent (`//a[@id='portal-logo']/..`) or pick the first match in the entire source (`(//input)[1]`).
Use a positional selector only if that order is significant.

Weaver groups the template's top-level elements under a temporary `template-source` root.
For a file that starts with `<html>`, use `./html/body` or `//html/body` rather than `/html/body`.
The temporary root isn't part of the template and can't itself be patched.

```{tip}
Read the `.pt` file, not just the rendered HTML.
If `<tal:loop>` wraps the `<li>` inside an `<ol>`, `ol > li` misses the item because the loop is an element in the source.
Use `ol li` or `ol > tal|loop > li` instead.
```

Selectors see elements and their source attributes, not text nodes, comments, computed TAL values or markup generated by Python.
A browser state such as `:hover` or a pseudo-element such as `::before` isn't an element in the template.

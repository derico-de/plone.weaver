# plone.weaver

Change the page templates of [Plone](https://plone.org) Blicca from an add-on,
without copying them. Blicca is the former Plone Classic UI.

An add-on ships patches: "put this inside the element with that id". Before
Zope compiles a template, plone.weaver applies the patches to its source.
The idea comes from template inheritance in Odoo's QWeb.

## Features

- **Several add-ons, one template.** Each add-on patches `main_template` or any
  other template. Nobody owns a copy, so changes from Plone still arrive.
- **Per site.** A patch can be limited to a browser layer. Sites in the same
  Zope process get different variants of a template.
- **Same variables.** A patch is part of the template. It uses the variables
  defined there, also inside a `tal:repeat`.
- **Mistakes show at startup.** Plone does not start when a patch no longer
  finds its element, or contains an invalid expression. The message names the
  patch, its file and the anchors the template has.
- **An overview.** `@@weaver-overview` on the site lists all patches and shows
  the resulting source.

## Requirements

- Plone 6.2 or later
- Python 3.11 or later

## Installation

Add the package to the dependencies of your project or add-on:

```toml
# pyproject.toml
dependencies = [
    "plone.weaver",
]
```

There is nothing to install in the Add-ons control panel. Without patches,
Plone renders as before.

## Writing a patch

Register a file in the `configure.zcml` of your add-on:

```xml
<configure
    xmlns="http://namespaces.zope.org/zope"
    xmlns:plone="http://namespaces.plone.org/plone">

  <include package="plone.weaver" />
  <plone:weave file="weave.xml" />

</configure>
```

The file has one `<template>` element per patch:

```xml
<templates>

  <template id="my.shop.basket"
            inherit="Products.CMFPlone:main_template"
            layer=".interfaces.IMyShopLayer">
    <xpath expr="//div[@id='portal-header']" position="inside">
      <div id="basket" i18n:domain="my.shop">
        <a href="${portal_url}/basket" i18n:translate="">Basket</a>
      </div>
    </xpath>
  </template>

</templates>
```

| Attribute | Meaning |
|---|---|
| `id` | Dotted name, unique across all add-ons |
| `inherit` | The template: `package:name`, or `package:path/to/name.pt` when the name exists more than once in the package |
| `layer` | Optional browser layer. Without it, the patch applies to every site |
| `depends` | Optional ids of patches for the same template that have to be applied before this one |

Restart Plone after changing the file.

### Positions

| `position` | Effect |
|---|---|
| `before`, `after` | Adds the content next to the element |
| `inside` | Adds the content at the end of the element |
| `replace` | Puts the content in place of the element. Without content, the element is removed |
| `attributes` | Changes attributes, see below |

```xml
<xpath expr="//a[@id='portal-logo']/img" position="attributes">
  <attribute name="class">my-logo</attribute>
  <attribute name="tal:attributes" add="width string:120" separator="; " />
  <attribute name="title" />
</xpath>
```

The first line sets an attribute, the second extends one, the third removes
one. The separator is a space if you leave it out.

### Expressions

`expr` is XPath 1.0 and has to match exactly one element. The prefixes `tal`,
`metal` and `i18n` are known, and `hasclass('a', 'b')` tests for classes:

- `//div[@id='content-core']`
- `//*[@metal:define-macro='listitem']`
- `//article[hasclass('row')]//a`
- `(//input)[1]`

Prefer `id`, `name`, `data-id`, slots and macros. Classes are for styling and
change more often.

### Order

A patch comes after the ones it `depends` on. Otherwise patches apply in the
alphabetical order of their ids, whichever add-on is loaded first. Where a
patch is not active, the patches that depend on it are not active either.

To change a patch of another add-on, register one with the same id in your
`overrides.zcml`.

## Viewlets, macros and listing views

**Viewlets** are patched through their template, for example
`plone.app.layout:viewlets/logo.pt`. When a patch fails while a viewlet
renders, Plone logs the error and renders the rest of the page.

**Macros**: a patch inside a macro shows up in every view that uses the macro.
A patch in the `content-core` macro of `plone.app.contenttypes:listing` also
reaches the summary view and the full view. Such a patch can only rely on
variables that every one of these views provides. The batch navigation, for
example, is used without a `batch` by the album view.

**Slots**: a patch can add a slot with `metal:define-slot`, and views can fill
it. A patch to the default content of a slot is not visible in views that fill
the slot. The summary view fills the `entry` slot of the listing, so a patch to
the `<article>` there shows in the listing view only.

The tabular view and the album view have a template of their own and need their
own patches.

## Limits

- Markup that Plone builds in Python is out of reach, such as the items of the
  global navigation.
- `ajax_main_template` is a separate template. A patch for `main_template` does
  not apply to it.
- Diazo rules see the patched page. Replacing an element that a rule selects
  affects the theme.
- A patch for a template does not apply to the file that `z3c.jbot` puts in its
  place.
- Two add-ons can contradict each other, for example when both replace the same
  element. Plone logs a warning at startup, and the template fails on a site
  where both are active.

## Finding errors

`@@weaver-overview` shows for each template which patches are active on the
site, and the resulting source with line numbers. Error messages that name a
file like `main_template.pt (woven)` refer to these line numbers.

## Development

```sh
uv sync --extra test
uv run invoke test
uv run invoke lint
```

## License

GPL-2.0-or-later

## Author

Maik Derstappen, [derico.de](https://derico.de), <md@derico.de>

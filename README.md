# plone.weaver

With `plone.weaver`, your add-on can customize page templates in
[Plone](https://plone.org) Blicca (formerly Classic UI) without overriding
entire templates or shadowing the originals.

Suppose your shop needs a basket link in the page header. The
[example patch](#writing-a-patch) uses XPath to find the `div` with the ID
`portal-header` in `main_template` and inserts the link inside it. Your add-on
ships only the patch, so there’s no template copy to keep in sync when you
upgrade Plone.

`plone.weaver` applies patches to the template source before Zope compiles it.
This approach is based on template inheritance in Odoo’s QWeb.

## Features

- **Combine patches from several add-ons.** A shop can add the basket link
  while a theme changes the footer in the same template.
- **Limit a patch to a browser layer.** Show the basket link only on sites
  where the shop is active, even if several sites share a Zope process.
- **Use local variables.** The basket link can use `portal_url` from
  `main_template`. Inside a `tal:repeat`, a patch can use the current item.
- **Derive a new template.** Keep the original in place for other views and
  define only what changes in yours.
- **Catch errors at startup.** If an XPath expression matches no elements
  or more than one, Plone refuses to start and reports the patch ID and file.
  The same check catches invalid template syntax.
- **Inspect the result.** Open `@@weaver-overview` at the site root to see
  which patches are active and read the resulting template source.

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

### Faster restarts

With many patches, compiling the templates for the startup checks takes time.
Chameleon can reuse compiled templates across restarts. Create a private cache
and set `CHAMELEON_CACHE` in the environment of the Plone process before it starts:

```sh
mkdir -p -m 700 var/chameleon-cache
export CHAMELEON_CACHE="$PWD/var/chameleon-cache"
```

The first start fills the cache. Plone still checks the patches on every start
and Chameleon recompiles changed templates. Only the account running Plone
should be able to write to the cache, since it contains Python code.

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
| `mode` | `extension` changes the template, this is the default. `primary` derives a new one, see [Deriving a template](#deriving-a-template) |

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

## Deriving a template

With `mode="primary"`, a patch leaves the original alone and defines a new
template under its `id`:

```xml
<templates>

  <template id="my.shop.cards" mode="primary" inherit="plone.app.contenttypes:listing">
    <xpath expr="//metal:block[@metal:define-slot='entry']/article" position="replace">
      <div class="card">${item_title}</div>
    </xpath>
  </template>

</templates>
```

Use it in a view or a viewlet like a `ViewPageTemplateFile`:

```python
from plone.app.contenttypes.browser.folder import FolderView
from plone.weaver.template import DerivedTemplate


class CardsView(FolderView):
    index = DerivedTemplate("my.shop.cards")

    def __call__(self):
        return self.index()
```

Other patches name it by its id, as in `inherit="my.shop.cards"`. They can
change it, or derive another template from it.

A derived template starts with everything that applies to the original on that
site: a patch for the listing also shows up in `my.shop.cards`. If it should
not, the derived template has to replace that part. `layer` and `depends` are
not allowed, since the view decides where the template is used.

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

## Together with z3c.jbot

Where `z3c.jbot` replaces a template, the patches apply to the replacement. An
override of the listing in your theme and a patch from an add-on work at the
same time, and derived templates start from the override.

The override has to contain the elements that the patches look for. Plone logs
a warning at startup when it does not, and the template fails on sites where
the override and the patch are both active.

## Limits

- Markup that Plone builds in Python is out of reach, such as the items of the
  global navigation.
- `ajax_main_template` is a separate template. A patch for `main_template` does
  not apply to it.
- Diazo rules see the patched page. Replacing an element that a rule selects
  affects the theme.
- Two add-ons can contradict each other, for example when both replace the same
  element. Plone logs a warning at startup, and the template fails on a site
  where both are active.

## Finding errors

`@@weaver-overview` shows for each template which patches are active on the
site, whether `z3c.jbot` replaces the template there, and the resulting source
with line numbers. Error messages that name a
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

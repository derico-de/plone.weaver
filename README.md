# <img src="docs/logo.svg" width="48" align="absmiddle" alt=""> plone.weaver

With `plone.weaver`, your add-on can change part of a [Plone](https://plone.org)
Blicca (formerly Classic UI) page template without copying the whole file.

Suppose your theme [adds a divider](#writing-a-patch) below each item in a
folder listing. Another add-on adds the publication date. Both can patch the
same template without one overriding the other.

![Plone supplies the linked titles. The theme adds a divider and another add-on adds a publication date to each item.](docs/listing.svg)

`plone.weaver` applies both patches to the template source before Zope
compiles it. Each add-on ships only its own change. For the divider, a
Bootstrap theme just adds `border-bottom` and `pb-3` to the existing `<article>`.

**What happens when you upgrade Plone?** If Plone fixes a link in the listing,
you get the fix without merging it into a local copy. If the element your
patch targets disappears, Plone reports the patch ID and file at startup.

This approach is inspired by template inheritance in Odoo’s QWeb.

## Features

- **Combine patches from several add-ons.** Your theme can style the listing
  while another add-on adds a publication date to each entry.
- **Limit a patch to a browser layer.** Apply the Bootstrap classes only on
  sites that use your theme, even if several sites share a Zope process.
- **Use local variables.** Inside the listing’s `tal:repeat`, a patch can use
  `item_title` and `item_link` to link to the current item.
- **Derive a new template.** Register a [card view](#deriving-a-template) in
  ZCML without writing a Python class or changing the standard listing view.
- **Select elements with XPath or CSS.** Write `expr="//div[@id='portal-header']"`
  or `css:expr="#portal-header"`, the prefix you know from Diazo.
- **Catch errors at startup.** If an expression matches no elements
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

In `weave.xml`, add one `<template>` element per patch. This patch selects
the `<article>` in the listing’s `entry` slot and adds two Bootstrap classes:

```xml
<templates>

  <template id="my.theme.dividers"
            inherit="plone.app.contenttypes:listing"
            layer=".interfaces.IMyThemeLayer">
    <xpath expr="//metal:block[@metal:define-slot='entry']/article"
           position="attributes">
      <attribute name="class" add="border-bottom pb-3" />
    </xpath>
  </template>

</templates>
```

`add` preserves the existing classes. In Plone 6.2, the result is
`<article class="mb-3 row border-bottom pb-3">`. Replace `IMyThemeLayer`
with your theme’s browser layer or omit `layer` to apply the patch to all sites.

| Attribute | Meaning |
|---|---|
| `id` | Dotted name, unique across all add-ons |
| `inherit` | `package:name`, `package:path/to/name.pt` if the name is ambiguous, or the ID of a derived template |
| `mode` | `extension` (default) changes the template. `primary` [derives a new one](#deriving-a-template) |
| `layer` | Optional browser layer for an extension. Omit it to apply the patch to every site |
| `depends` | Optional space-separated IDs of extensions to the same template that must run first |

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
</xpath>
```

The first line sets the logo’s CSS class. The second appends a width to
`tal:attributes`, separating it from the previous expression with `; `.
The default separator is a space. To remove an attribute, leave its value
empty, for example `<attribute name="class" />`.

### Expressions

`expr` is XPath 1.0 and has to match exactly one element. It can select
by element name and attributes, not by text content. The prefixes `tal`,
`metal`, `i18n` and `meta` are known. `hasclass('a', 'b')` tests for both classes:

- `//div[@id='content-core']`
- `//*[@metal:define-macro='listitem']`
- `//article[hasclass('row')]//a`
- `(//input)[1]`

Prefer `id`, `name`, `data-id`, slots and macros. Classes are for styling and
change more often.

### CSS selectors

Use `css:expr` in place of `expr` to write a CSS selector, as in a Diazo rule.
You don’t have to declare the `css` prefix:

```xml
<xpath css:expr="#portal-logo > img" position="attributes">
  <attribute name="class" add="rounded" />
</xpath>
```

Plone translates the selector to XPath, so it also has to match exactly one
element. Write `|` instead of `:` after the prefixes `tal`, `metal`, `i18n` and `meta`:

| CSS | XPath |
|---|---|
| `#content-core` | `//*[@id='content-core']` |
| `article.row a` | `//article[hasclass('row')]//a` |
| `metal\|block > article` | `//metal:block/article` |
| `[metal\|define-macro='listitem']` | `//*[@metal:define-macro='listitem']` |

A selector sees the template source, not the rendered page. In
`<ol><tal:loop><li>`, the `<li>` is not a child of the `<ol>`: `ol > li` does
not match it, but `ol li` does. XPath can do more, for example
select a parent or the first match in the template with `(//input)[1]`.

### Order

A patch comes after the ones it `depends` on. Otherwise patches apply in the
alphabetical order of their IDs, regardless of which add-on loads first. Where a
patch is not active, the patches that depend on it are not active either.

To change a patch of another add-on, register one with the same id in your
`overrides.zcml`.

## Deriving a template

With `mode="primary"`, a patch leaves the original alone and defines a new
template under its `id`. To show each item as a Bootstrap card, add this
`<template>` to `weave.xml` alongside the divider patch:

```xml
<template id="my.theme.cards" mode="primary" inherit="plone.app.contenttypes:listing">
  <xpath expr="//metal:block[@metal:define-slot='entry']/article" position="replace">
    <article class="card mb-3">
      <a class="card-body" href="${item_link}">${item_title}</a>
    </article>
  </xpath>
</template>
```

Register the new view next to `<plone:weave>` in `configure.zcml`:

```xml
<plone:weaverPage
    name="cards_view"
    for="plone.dexterity.interfaces.IDexterityContainer"
    class="plone.app.contenttypes.browser.folder.FolderView"
    template="my.theme.cards"
    layer=".interfaces.IMyThemeLayer"
    permission="zope2.View"
    />
```

Restart Plone and open `@@cards_view` on a folder that contains some items.
You’ll see cards there and the usual listing at `@@listing_view`.

`plone:weaverPage` works like `browser:page`, but `template` is the ID of a
`mode="primary"` template instead of a file path. Plone checks the ID at
startup. `class` supplies the methods the template calls, such as
`FolderView.batch()` for the listing. Omit `class` if the template needs no
special view logic. You don’t need a Python subclass for each layout.

Put `layer` on the page registration to limit where the view is available.
The `mode="primary"` template itself accepts neither `layer` nor `depends`.
It starts with all patches active on the original for the current site. Here
the card replaces the entire `<article>`, so the divider classes disappear.
Patches to other parts of the listing still apply.

Other patches can use `inherit="my.theme.cards"` to change the card view or
derive another template from it.

### Using a derived template in Python

If you need custom Python logic, you can still register a regular
`browser:page` with a class and no `template` attribute. In the view or
viewlet class, use `DerivedTemplate` in place of `ViewPageTemplateFile`:

```python
from plone.app.contenttypes.browser.folder import FolderView
from plone.weaver.template import DerivedTemplate


class CardsView(FolderView):
    index = DerivedTemplate("my.theme.cards")

    def __call__(self):
        return self.index()
```

## Viewlets, macros and listing views

**Viewlets** are patched through their template, for example
`plone.app.layout:viewlets/logo.pt`. When a patch fails while a viewlet
renders, Plone logs the error and renders the rest of the page.

### Why does the divider appear in the listing but not in the summary?

The listing, summary and full views share the `content-core` macro from
`plone.app.contenttypes:listing`. Think of a macro as a reusable piece of a
page. A **slot** is a part of that macro that another template can replace.

- **Listing:** `<metal:block define-slot="entry">` contains the default
  `<article>` for each item. The divider patch adds classes to this article.
- **Summary:** `<metal:entry fill-slot="entry">` supplies a different
  `<article>` for each item. Plone renders that article instead of the
  one you patched. The full view also supplies its own entry.

To add the same divider to the summary, target the article in the template
that **fills** the slot:

```xml
<template id="my.theme.summary_dividers"
          inherit="plone.app.contenttypes:listing_summary"
          layer=".interfaces.IMyThemeLayer">
  <xpath expr="//metal:entry[@metal:fill-slot='entry']/article"
         position="attributes">
    <attribute name="class" add="border-bottom pb-3" />
  </xpath>
</template>
```

For a change that should appear in all three views, look for a shared element
outside the slots. For example, you can insert an item count before
`//tal:listing` in `plone.app.contenttypes:listing`.

You can also add a slot in a patch with `metal:define-slot="teaser"`. Views
that supply `metal:fill-slot="teaser"` show their own teaser. The others show
whatever you put inside the slot as its default.

The tabular and album views use their own listing templates. They still share
other macros, such as batch navigation. When patching a shared macro, check
which variables each view supplies: the album view calls the navigation macro
without a `batch`.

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

Open `@@weaver-overview` at the site root with the `cmf.ManagePortal`
permission. For each template you can see which patches are active, whether
`z3c.jbot` replaces the template, and the resulting source with line numbers.
Errors in files like `main_template.pt (woven)` refer to these line numbers.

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

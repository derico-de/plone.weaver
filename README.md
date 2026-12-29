# <img src="docs/logo.svg" width="60" align="absmiddle" alt=""> plone.weaver

With `plone.weaver`, your add-on can change part of a [Plone](https://plone.org)
Blicca (formerly Classic UI) page template without copying the whole file.

Suppose your theme [adds a divider](#writing-a-patch) below each item in a
folder listing. Another add-on [adds the publication date](docs/tutorials/first-patch.md).
Both can patch the same template without one overriding the other.

![Plone supplies the linked titles. The theme adds a divider and another add-on adds a publication date to each item.](docs/listing.svg)

`plone.weaver` applies both patches to the template source before Zope
compiles it. Each add-on ships only its own change. For the divider, a
Bootstrap theme just adds `border-bottom` and `pb-3` to the existing `<article>`.

**What happens when you upgrade Plone?** If Plone fixes a link in the listing,
you get the fix without merging it into a local copy. If the element your
patch targets disappears, Plone reports the patch ID and file at startup.
You can also [start Plone without the broken patches](docs/how-to-guides/troubleshooting.md#start-plone-without-the-broken-patches)
while you fix them.

This approach is inspired by template inheritance in Odoo’s QWeb.

## Installation

Use Plone 6.2 or later and Python 3.11 or later. Add the package to the
dependencies of your project or add-on and update your environment:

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

Replace `IMyThemeLayer` with your theme’s browser layer or omit `layer` to
apply the patch to all sites. Restart Plone and open `@@listing_view` on a
folder. In Plone 6.2, `add` preserves the existing classes, giving you
`<article class="mb-3 row border-bottom pb-3">`.

## Documentation

Start with the [plone.weaver documentation](docs/index.md) or go directly to:

- [Weave files, XPath and CSS selectors](docs/reference/weave-files.md)
- [All five positions and how to set, append or remove attributes](docs/reference/positions.md)
- [Browser layers, dependencies and patch order](docs/concepts/patch-order.md)
- [Macros, slots and listing views](docs/how-to-guides/listing-views.md)
- [Deriving a card view](docs/how-to-guides/cards-view.md) with [`plone:weaverPage` or `DerivedTemplate`](docs/reference/pages.md)
- [Inspecting `@@weaver-overview`, troubleshooting and faster restarts](docs/how-to-guides/troubleshooting.md)

## Development

```sh
uv sync --extra test
uv run invoke test
uv run invoke lint
```

Build the MyST documentation with Sphinx and open `build/docs/index.html`:

```sh
uv run --no-project --with-requirements docs/requirements.txt sphinx-build -nW docs build/docs
```

## License

GPL-2.0-or-later

## Author

Maik Derstappen, [derico.de](https://derico.de), <md@derico.de>

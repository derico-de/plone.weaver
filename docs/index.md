---
myst:
  html_meta:
    description: Patch Plone page templates with XPath or CSS, combine changes from multiple add-ons, and derive new views without copying templates.
---

# plone.weaver

`plone.weaver` lets an add-on change part of a Plone Blicca (formerly Classic UI) page template without copying the file.
For example, a theme can add dividers to a folder listing while another add-on adds publication dates.
Plone still supplies the links and titles.

![A folder listing with linked titles from Plone, dividers from a theme, and publication dates from an add-on.](listing.svg)

Weaver applies each change, called a **patch**, to the template source before Chameleon compiles it.
A patch inside a loop can use the current item, even though its selector matches just one element in the source.

## Start here

[Add publication dates to a listing](tutorials/first-patch.md) takes you from installation to checking the result in Plone.
Then read [how patches combine](concepts/patch-order.md) to limit a change to one site or build on another add-on's patch.

## How-to guides

- [Change the summary view as well as the listing](how-to-guides/listing-views.md)
- [Create a card view without changing the original](how-to-guides/cards-view.md)
- [Inspect the patched source and troubleshoot errors](how-to-guides/troubleshooting.md)

## Reference

- [Weave files and selectors](reference/weave-files.md) — `plone:weave`, `template`, `xpath`, XPath and CSS syntax.
- [Positions and attributes](reference/positions.md) — `before`, `after`, `inside`, `replace`, `attributes` and `attribute`.
- [Derived pages and templates](reference/pages.md) — `plone:weaverPage` and `DerivedTemplate`.

```{toctree}
:caption: Tutorial
:hidden:

tutorials/first-patch
```

```{toctree}
:caption: Concepts
:hidden:

concepts/patch-order
```

```{toctree}
:caption: How-to guides
:hidden:

how-to-guides/listing-views
how-to-guides/cards-view
how-to-guides/troubleshooting
```

```{toctree}
:caption: Reference
:hidden:

reference/weave-files
reference/positions
reference/pages
```

# How patches combine

Use `inherit` to choose **what** to patch, `layer` to choose **where** an extension is active, and `depends` to state **which other extensions it needs**.
The order in which add-ons load doesn't decide which patch wins.

## Extension or primary?

- An **extension** changes the template everywhere the extension is active.
  This is the default mode.
- A **primary** patch gives a modified template a new ID.
  The original remains available.
  A view can render the new template, and other patches can extend it or derive another template from it.

For example, use an extension for a divider that belongs in the normal listing.
Use a primary patch for a [card view](../how-to-guides/cards-view.md) that should be available alongside the listing.

## A patch that needs another patch

Suppose a theme wants to style the date added in the [tutorial](../tutorials/first-patch.md).
The date isn't in Plone's original `listing.pt`, so the theme must declare which patch creates it.
Add this record inside the theme's `<templates>` element, using the theme's actual browser layer.

```xml
<template id="my.design.muted-date"
          inherit="plone.app.contenttypes:listing"
          layer=".interfaces.IMyThemeLayer"
          depends="my.news.publication-date">
  <xpath css:expr=".publication-date" position="attributes">
    <attribute name="class" add="text-body-secondary" />
  </xpath>
</template>
```

Both extensions target the **same template**.
Using `inherit="my.news.publication-date"` would fail because that ID names an extension, not a primary template.

At startup, Weaver checks the theme patch with its prerequisites, even though `my.design` sorts before `my.news`.
If the news add-on isn't loaded at all, the dependency is missing and startup fails.

At render time, the request must provide the theme layer for the second patch to run.
If the date patch also has a layer, both layers must be active.
An inactive patch disables everything that depends on it, including indirect dependents.
This lets sites in one process share code without sharing the same layout.

## Order within a template

1. Weaver picks the extension with the alphabetically first ID among those whose dependencies have already run.
2. It applies the extension's `<xpath>` operations in file order.
   Each selector sees the result of the preceding operation.
3. It repeats until no extensions remain.
   Missing dependencies and cycles are configuration errors.

Don't rely on alphabetical order to target markup another patch creates.
Weaver checks each extension against the original and its declared prerequisites, not every extension that might happen to run first.

To **replace** another add-on's patch instead of extending its work, register a weave file from your add-on's `overrides.zcml` with the same patch ID.
The overriding record takes the place of the original record.
Two normal registrations of the same ID conflict.

## Order for a derived template

For each request, Weaver starts from the original file, or its active `z3c.jbot` replacement.
It applies the parent's active extensions, then the primary patch, then active extensions targeting the new ID.
The same rule applies at each level of a chain.

For example, a primary patch that replaces the listing's entire `<article>` also removes a date inserted inside it.
A patch outside that article survives.
To change the resulting card, target the primary ID in `inherit`.

```{important}
A primary patch can't declare `depends` or `layer`.
It must work against its parent without optional extensions, even though it sees their changes at render time.
Put a layer on the page registration to limit where the view is available.
Use `permission` to control who can open it.
```

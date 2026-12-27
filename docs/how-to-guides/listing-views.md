# Patch more than one listing view

A patch to the standard listing's `<article>` can work in `@@listing_view` and have no effect in `@@summary_view`.
The two views share a macro but supply different markup for each entry.

## Find the template that owns the element

The listing, summary and full views share the `content-core` macro from `plone.app.contenttypes:listing`.
A **macro** is a reusable piece of a template.
A **slot** is a part of that macro that another template can replace.

| View | What renders each entry |
| --- | --- |
| `@@listing_view` | The default content of `<metal:block define-slot="entry">` in `listing.pt`. |
| `@@summary_view` | `<metal:entry fill-slot="entry">` in `listing_summary.pt`, replacing the default. |
| `@@full_view` | Its own fill for the entry slot. |
| `@@tabular_view`, `@@album_view` | Separate listing templates. |

## Add the same divider to the summary

Start with the [divider patch for the standard listing](../reference/weave-files.md).
Add the following record inside the same `<templates>` element.
It targets `fill-slot` in the summary rather than `define-slot` in the listing.

```xml
<template id="my.theme.summary_dividers"
          inherit="plone.app.contenttypes:listing_summary">
  <xpath expr="//metal:entry[@metal:fill-slot='entry']/article"
         position="attributes">
    <attribute name="class" add="border-bottom pb-3" />
  </xpath>
</template>
```

Restart Plone and open both `@@listing_view` and `@@summary_view` on the same folder.
With Bootstrap styles loaded, both views show a border and padding below each entry.
If the original patch uses a browser layer, put the same `layer` on the summary patch.

## Change a shared macro once

For a change that belongs in all three views, select an element outside the replaced slots.
For example, to show the number of items on the current page before the results, add this patch to the listing template.

```xml
<template id="my.theme.batch-size" inherit="plone.app.contenttypes:listing">
  <xpath expr="//tal:listing" position="before">
    <p class="batch-size" tal:condition="batch">${python:len(batch)}</p>
  </xpath>
</template>
```

Check that each caller supplies the variables you use.
For example, the album view can call the shared batch navigation macro without a `batch` variable.

You can also introduce a slot in a patch with `metal:define-slot="teaser"`.
Put the default content in the slot.
Views that provide `metal:fill-slot="teaser"` will show their own content instead.

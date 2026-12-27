# Create a card view

To offer `@@cards_view` alongside `@@listing_view`, derive a template instead of replacing the standard one.
This example reuses Plone's folder view, including its batching and item links.
It requires no Python subclass.

## Derive the template

[Register a weave file](../tutorials/first-patch.md) if you don't have one yet.
Inside `<templates>`, add a record with `mode="primary"`.

```xml
<template id="my.theme.cards" mode="primary" inherit="plone.app.contenttypes:listing">
  <xpath expr="//metal:block[@metal:define-slot='entry']/article" position="replace">
    <article class="card mb-3">
      <a class="card-body" href="${item_link}">${item_title}</a>
    </article>
  </xpath>
</template>
```

The item loop defines `item_link` and `item_title` outside the article, so the new markup can use both variables.
The card replaces the entire original article, including any earlier changes inside it.
Other parts of the listing keep their [active patches](../concepts/patch-order.md).

## Register the page

Put this directive next to `<plone:weave>` in `configure.zcml`.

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

Replace `.interfaces.IMyThemeLayer` with your browser layer, or omit `layer` to register the page on the default browser layer.
Put this restriction on the page, not the primary template.
`FolderView` supplies the methods the original template calls, such as `batch()`.
Omit `class` only for templates that need no special view logic.

## Compare the two views

Restart Plone and open a folder with visible items on a site where the page is registered.
At `@@cards_view` each item should have a linked title in a Bootstrap card.
At `@@listing_view` the normal listing should still appear.

To change only the card view later, add an extension with `inherit="my.theme.cards"`.
To create a third layout based on the cards, use the same `inherit` with `mode="primary"` and a new ID.
For custom Python logic, see [Derived pages and templates](../reference/pages.md).

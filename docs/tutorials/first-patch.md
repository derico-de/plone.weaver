# Add publication dates to a listing

In this tutorial you'll add the publication date below each title in Plone's standard folder listing.
Items without a date will keep their usual appearance.
You'll need a Plone 6.2 or later site running Blicca, Python 3.11 or later, and an add-on whose `configure.zcml` Plone loads.

## Install Weaver

Add `plone.weaver` to the existing `dependencies` list under `[project]` in your add-on's `pyproject.toml`.

```toml
dependencies = [
    "plone.weaver",
]
```

Update the environment that runs Plone, for example with `uv sync` in a uv project.
Weaver has no profile to install in the Add-ons control panel.

## Find the insertion point

Open `browser/templates/listing.pt` in the installed `plone.app.contenttypes` package.
Inside the loop over the results, the template defines `obj` as the current content object.
After the title link, you'll find the opening tag of the byline macro.

```html
<metal:block metal:define-macro="document_byline">
```

Insert the date **before** this block.
That puts it in the loop, outside the byline's conditions and outside the macro that other views reuse.
The browser's page inspector won't show the `metal:block` because it only exists in the template source.

## Register a weave file

In your add-on's `configure.zcml`, declare the `plone` namespace and add the two directives shown here.
If the file already has a `<configure>` element, keep that one.

```xml
<configure
    xmlns="http://namespaces.zope.org/zope"
    xmlns:plone="http://namespaces.plone.org/plone">

  <include package="plone.weaver" />
  <plone:weave file="weave.xml" />

</configure>
```

Create `weave.xml` next to `configure.zcml` and include it in your add-on's distribution.

```xml
<templates>
  <template id="my.news.publication-date" inherit="plone.app.contenttypes:listing">
    <xpath expr="//metal:block[@metal:define-macro='document_byline']"
           position="before">
      <div class="publication-date"
           tal:define="published obj/effective_date|nothing"
           tal:condition="published"
           tal:content="python:view.toLocalizedTime(published)"></div>
    </xpath>
  </template>
</templates>
```

`inherit` identifies the template, `expr` selects one element, and `position` tells Weaver where to put the new markup.
Plone runs the TAL expressions for each item.
`tal:condition` skips the whole `<div>` when the item has no effective date.
The listing view formats the date for the current locale.

## Check the result

1. Restart Plone so it reads the new file.
2. In a folder, set a publishing date on one item and leave it blank on another.
   Use an account that can see both items.
3. Open `@@listing_view` on the folder.
   Only the dated item should have a date below its title.
4. With the `cmf.ManagePortal` permission, open `@@weaver-overview` at the site root.
   Under `listing.pt`, select **Show the woven source** and find `my.news.publication-date`.

```{note}
Without a `layer`, this patch applies to every site in the Zope process.
See [how patches combine](../concepts/patch-order.md) to restrict it to sites that use your add-on.
```

If the date doesn't appear, [check the active patches and the woven source](../how-to-guides/troubleshooting.md).

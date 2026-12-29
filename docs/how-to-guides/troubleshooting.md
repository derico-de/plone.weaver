# Troubleshoot a patch

## Plone won't start

Read the first Weaver error in the startup log.
If a selector matches the wrong number of elements, the error names the patch, weave file, target and number of matches.
Weaver also lists possible anchors from the template, such as `@id='portal-header'` or `@metal:define-slot='entry'`.

| Symptom | What to check |
| --- | --- |
| `matches 0 elements` | Check the `.pt` source, including `tal:` and `metal:` wrappers. If another extension creates the target, declare it in `depends`. |
| More than one match | Narrow the selector with a stable ancestor, slot or macro. Each operation must select one element. |
| Ambiguous `inherit` | Copy the package-relative path including `.pt` from the error. |
| Missing or circular `depends` | Check the spelling, target and order of prerequisites. Dependencies must be extensions of the same template, with no cycle. |
| No template with mode primary | Check that the ID refers to a registered primary template, not an extension or a view name. |
| Invalid template | Check closing tags and TAL expressions in the inserted markup. |

Weaver compiles each patch against the original file with the necessary primary chain and declared dependencies.
This catches syntax errors even for patches on inactive layers.
It can't check whether a variable will exist when a view renders.

## Start Plone without the broken patches

By default, an error in a patch stops the startup, so a broken page can't reach production unnoticed.
To keep the site running while you fix the patch, set `PLONE_WEAVER_SKIP_BROKEN` to `true` in `zope.conf` and restart Plone:

```
<environment>
    PLONE_WEAVER_SKIP_BROKEN true
</environment>
```

You can also set it for a single start in the shell with `export PLONE_WEAVER_SKIP_BROKEN=true`.

Weaver then leaves out each patch that has an error, along with the patches and derived templates that need it.
All other patches still apply.
If a weave file can't be parsed at all, Weaver leaves out the whole file.
If two weave files use the same patch ID and neither overrides the other, Weaver keeps the patch that is loaded first.
Pages whose derived template is missing show an error when opened.

Weaver logs each error and lists it at the top of `@@weaver-overview`.
Fix the errors and restart Plone to apply the patches.

The option covers weave files and the patches in them.
Other ZCML errors still stop the startup, such as an unknown directive, a missing permission or two pages with the same name.
The option doesn't change how patches combine on a site, so the conflicts described below can still break a page.

## Plone starts but logs a conflict

`Not all patches for … fit together` means a combination failed, not necessarily that your site uses it.
Weaver tries all patches together on the original and on known `z3c.jbot` overrides.
It warns instead of stopping startup because the layers might never be active together.

For example, one patch removes the element that a second patch selects.
Each works alone, but a site running both cannot render that template.
Check the [order and layers](../concepts/patch-order.md) on the affected site.
If `z3c.jbot` replaces the file, the active patches must also work on that replacement.

## Inspect the source for this site

1. With the `cmf.ManagePortal` permission, open `@@weaver-overview` at the site root.
   The overview doesn't use `main_template` or Diazo, so it remains accessible if a patch breaks the main template.
2. Locate the file or derived template ID.
   Check the patch IDs, files, browser layers and **Active on this site** column.
   For a derived template, also check its parent. The overview identifies an active `z3c.jbot` override.
3. Select **Show the woven source**.
   This shows the source after the active patches, or the error that prevented Weaver from combining them.
4. Match a traceback such as `main_template.pt (woven)` to the line numbers here, not to the original `.pt` file.

```{note}
If a derived template has extensions of its own, the overview can show the original file instead of the active `z3c.jbot` replacement.
Check the parent template's override path and compare that file before relying on the derived template's line numbers.
```

Weaver marks inserted content with comments such as `<!--! my.news.publication-date -->` and `<!--! /my.news.publication-date -->`.
Chameleon drops these comments from the rendered HTML.
Attribute edits change the opening tag directly, without marker comments.

## The patch is active but I can't see the change

- Check whether a view [fills a slot](listing-views.md) and replaces the content you changed.
- Check whether `tal:condition`, `tal:replace`, `tal:content` or `tal:attributes` changes the result at render time.
- For a viewlet, patch its template, for example `plone.app.layout:viewlets/logo.pt`.
  A rendering error can appear in the Plone log while the rest of the page still renders.
- `ajax_main_template` is a separate file. Patching `main_template` doesn't change it.
- Diazo sees the rendered page after Weaver's changes. Check whether a theme rule replaces the result or now misses its target.
- Weaver cannot select markup built entirely in Python, such as individual global navigation items.

## Speed up restarts

If compiling many templates slows startup, set `CHAMELEON_CACHE` in the Plone process environment before starting it.

```sh
mkdir -p -m 700 var/chameleon-cache
export CHAMELEON_CACHE="$PWD/var/chameleon-cache"
```

The first start fills the cache.
Weaver still checks patches on each start, but Chameleon can reuse compiled templates that haven't changed.
Only the account running Plone should be able to write to the directory because it contains executable Python code.

# Changelog

## 1.0.0a4 (unreleased)


- Nothing changed yet.


## 1.0.0a3 (2026-12-29)


- Set `PLONE_WEAVER_SKIP_BROKEN=true` to start Plone without the patches that have errors, instead of not at all. Of several patches with the same id, the first one is kept. The log and `@@weaver-overview` list what was skipped and why.


## 1.0.0a2 (2026-12-29)

- Add MyST documentation with a listing tutorial and a reference for weave files, selectors, positions, attributes and derived views.
- Plone starts faster with many patches: the startup checks compile each patched template once instead of twice and search each package for templates only once.
- A conflict between patches from several weave files is logged once instead of once per file.
- Wildcards in `inherit`, such as `my.shop:car*`, are an error. They used to select a template when only one matched.


## 1.0.0a1 (2026-12-27)

- Initial release.
- `plone:weave` directive: patch page templates with XPath, limited to a browser layer and ordered with `depends`.
- `css:expr` selects an element with a CSS selector instead of XPath, as in Diazo.
- `mode="primary"` derives a new template, `DerivedTemplate` renders it in a view or viewlet.
- `plone:weaverPage` registers a derived template as a browser page without a Python wrapper.
- Patches apply to `z3c.jbot` overrides of a template.
- Patches are checked when Plone starts.
- Resolve each template path only once per ZCML run, even across add-ons.
- A template that Plone reads again in every request, such as the frame of the control panels, is woven once.
- `@@weaver-overview` lists the patches and shows the woven source of a template.
- German translation.

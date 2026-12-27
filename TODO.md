# Future work

## Extract a standalone Chameleon patch library

- [ ] Make Weaver usable without Plone or Zope, for example in a Pyramid
  application. Independent extensions should be able to change the same
  template before compilation, even where the author provided no METAL slot.

Move source parsing, XPath and CSS selectors, patch operations, validation,
dependency ordering and template inheritance into a library tentatively named
`chameleon-weaver`. Expose a Python API that reads weave files and applies
patches to template source. Aim for just `Chameleon`, `lxml` and `cssselect`
as runtime dependencies.

Keep ZCML registration, browser layers, `z3c.jbot`, Zope template compilation
and caching, and `@@weaver-overview` in `plone.weaver`. Existing weave files
and ZCML registrations should work unchanged.

Verify the split with a plain Chameleon `PageTemplate` in an environment
without Plone or Zope. Have two extensions style a listing and insert a price
inside its `tal:repeat`. Check that each row shows the right price and that a
missing or ambiguous target reports the patch ID and file.

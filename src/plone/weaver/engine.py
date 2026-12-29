"""The page template engine that weaves patches into a template before compiling it.

Functions take the ``names`` of a template: the path and file name of a template
file, or the id of a derived template.
"""

from functools import lru_cache
from os.path import basename
from os.path import isabs
from os.path import realpath

from Products.PageTemplates.engine import Program
from zope.component import getGlobalSiteManager
from zope.globalrequest import getRequest
from zope.interface import provider
from zope.pagetemplate.interfaces import IPageTemplateEngine

from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError
from plone.weaver.jbot import current_name


def registered_patches():
    return [patch for _name, patch in getGlobalSiteManager().getUtilitiesFor(IPatch)]


def template_names(source):
    """Return the names patches can use for a template file or a derived template.

    The file name matters for z3c.jbot, which renders
    ``Products.CMFPlone.browser.templates.main_template.pt`` in place of the original.
    """
    if not isabs(source):
        return (source,)
    return (realpath(source), current_name(basename(source)))


def derivation(names):
    """Return the patch with mode primary that defines a derived template, or None."""
    for name in names:
        patch = getGlobalSiteManager().queryUtility(IPatch, name=name)
        if patch is not None and patch.mode == "primary":
            return patch
    return None


def template_file(template):
    """Return the file a template is in the end derived from."""
    seen = []
    while not isabs(template):
        patch = derivation((template,))
        if patch is None:
            raise WeaveError(f"There is no template with mode primary and the id {template!r}")
        if template in seen:
            raise WeaveError(f"These templates inherit from each other: {', '.join(seen)}")
        seen.append(template)
        template = patch.template
    return template


def extensions(names):
    """Return the patches that change a template, in the order they apply."""
    ordered, stuck = sort_extensions(names)
    if stuck:
        ids = ", ".join(patch.id for patch in stuck)
        raise WeaveError(f"Patches with missing or circular depends for {names[0]}: {ids}")
    return ordered


def sort_extensions(names):
    """Return the ordered patches of a template, and those with missing or circular depends.

    A patch comes after the ones it depends on. Otherwise the id decides, so
    the order does not change with the order in which add-ons are loaded.
    """
    remaining = sorted(
        (
            patch
            for patch in registered_patches()
            if patch.mode == "extension"
            and (patch.template in names or patch.override_name in names)
        ),
        key=lambda patch: patch.id,
    )
    ordered = []
    while remaining:
        done = {patch.id for patch in ordered}
        ready = next((patch for patch in remaining if done.issuperset(patch.depends)), None)
        if ready is None:
            break
        remaining.remove(ready)
        ordered.append(ready)
    return ordered, remaining


def select_patches(names, is_wanted):
    """Return the wanted patches of a template, in order.

    A derived template starts with the patches of the template it inherits from.
    A patch is left out together with the patch it depends on.
    """
    selected = []
    derived = derivation(names)
    if derived is not None:
        selected = [*select_patches((derived.template,), is_wanted), derived]
    ids = set()
    for patch in extensions(names):
        if is_wanted(patch) and ids.issuperset(patch.depends):
            selected.append(patch)
            ids.add(patch.id)
    return selected


def active_patches(names, request):
    """Return the patches that apply to this request, in order."""
    return select_patches(
        names, lambda patch: patch.layer is None or patch.layer.providedBy(request)
    )


def all_patches(names):
    """Return the patches that apply on a site that has every layer, in order."""
    return select_patches(names, lambda patch: True)


def changed_templates(patches):
    """Return the templates the patches change, with everything derived from them.

    Each one comes with the name of a z3c.jbot override of its file.
    """
    changed = {patch.template: patch.override_name for patch in patches}
    pending = list(changed)
    while pending:
        template = pending.pop()
        for patch in registered_patches():
            is_derived = patch.mode == "primary" and patch.template == template
            if is_derived and patch.id not in changed:
                changed[patch.id] = changed[template]
                pending.append(patch.id)
    return sorted(changed.items())


def weave(text, patches):
    for patch in patches:
        text = patch.apply(text)
    return text


def cook_woven(template, text, patches, engine, content_type):
    # The file name has a suffix because line numbers refer to the woven source.
    return Program.cook(f"{template} (woven)", weave(text, patches), engine, content_type)


# For templates that Plone reads again in every request, such as prefs_main_template.
cook_woven_cached = lru_cache(maxsize=256)(cook_woven)


def check_woven(template, text, patches, engine, content_type):
    """Raise an error if the woven template or one of its expressions is invalid."""
    # Zope always compiles leniently first, so it gets an empty source to compile.
    program, _macros = cook_woven(template, "", (), engine, content_type)
    program.template.strict = True
    program.template.write(weave(text, patches))


@provider(IPageTemplateEngine)
class WeavingProgram(Program):
    """Renders the variant of a template that fits the current request.

    Sites in one process can have different add-ons, so the patches are chosen
    per request. Each combination is woven and compiled once.
    """

    @classmethod
    def cook(cls, source_file, text, engine, content_type):
        if not source_file:
            return Program.cook(source_file, text, engine, content_type)
        program, stock_macros = super().cook(source_file, text, engine, content_type)
        program.names = template_names(source_file.removeprefix("file:"))
        program.stock_macros = stock_macros
        program.cook_arguments = (engine, content_type)
        program.variants = {}
        return program, WovenMacros(program)

    def variant(self):
        """Return the program and macros for the current request, or None for stock."""
        patches = tuple(active_patches(self.names, getRequest()))
        if not patches:
            return None
        if patches not in self.variants:
            self.variants[patches] = cook_woven_cached(
                self.names[0], self.template.body, patches, *self.cook_arguments
            )
        return self.variants[patches]

    def __call__(self, context, macros, tal=True, **options):
        variant = self.variant()
        if variant is None:
            return super().__call__(context, macros, tal=tal, **options)
        program, macros = variant
        return program(context, macros, tal=tal, **options)


class WovenMacros:
    """The macros of the variant that fits the current request."""

    __allow_access_to_unprotected_subobjects__ = True

    def __init__(self, program):
        self._program = program

    @property
    def _macros(self):
        variant = self._program.variant()
        return variant[1] if variant else self._program.stock_macros

    def __getitem__(self, name):
        return self._macros[name]

    @property
    def names(self):
        return self._macros.names

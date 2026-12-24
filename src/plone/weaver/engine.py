"""The page template engine that weaves patches into a template before compiling it."""

from os.path import realpath

from Products.PageTemplates.engine import Program
from zope.component import getGlobalSiteManager
from zope.globalrequest import getRequest
from zope.interface import provider
from zope.pagetemplate.interfaces import IPageTemplateEngine

from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError


def registered_patches():
    return [patch for _name, patch in getGlobalSiteManager().getUtilitiesFor(IPatch)]


def patches_for(template):
    """Return the patches of a template in the order they apply.

    A patch comes after the ones it depends on. Otherwise the id decides, so
    the order does not change with the order in which add-ons are loaded.
    """
    remaining = sorted(
        (patch for patch in registered_patches() if patch.template == template),
        key=lambda patch: patch.id,
    )
    ordered = []
    while remaining:
        done = {patch.id for patch in ordered}
        ready = next((patch for patch in remaining if done.issuperset(patch.depends)), None)
        if ready is None:
            stuck = ", ".join(patch.id for patch in remaining)
            raise WeaveError(f"Patches with missing or circular depends for {template}: {stuck}")
        remaining.remove(ready)
        ordered.append(ready)
    return ordered


def active_patches(template, request):
    """Return the patches that apply to this request, in order.

    A patch is skipped together with the patch it depends on.
    """
    active = []
    for patch in patches_for(template):
        on_layer = patch.layer is None or patch.layer.providedBy(request)
        if on_layer and {active_patch.id for active_patch in active}.issuperset(patch.depends):
            active.append(patch)
    return active


def weave(text, patches):
    for patch in patches:
        text = patch.apply(text)
    return text


def cook_woven(template, text, patches, engine, content_type):
    # The file name has a suffix because line numbers refer to the woven source.
    return Program.cook(f"{template} (woven)", weave(text, patches), engine, content_type)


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
        program.path = realpath(source_file.removeprefix("file:"))
        program.stock_macros = stock_macros
        program.cook_arguments = (engine, content_type)
        program.variants = {}
        return program, WovenMacros(program)

    def variant(self):
        """Return the program and macros for the current request, or None for stock."""
        patches = tuple(active_patches(self.path, getRequest()))
        if not patches:
            return None
        if patches not in self.variants:
            self.variants[patches] = cook_woven(
                self.path, self.template.body, patches, *self.cook_arguments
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

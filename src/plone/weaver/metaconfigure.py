"""The ``plone:weave`` directive."""

import logging
from importlib import import_module
from pathlib import Path

from Products.Five.browser.pagetemplatefile import getEngine
from zope.component.zcml import utility
from zope.configuration.fields import Path as PathField
from zope.interface import Interface

from plone.weaver.engine import cook_woven
from plone.weaver.engine import patches_for
from plone.weaver.engine import weave
from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError
from plone.weaver.patch import read_template
from plone.weaver.patch import read_weave_file


logger = logging.getLogger("plone.weaver")

# After every registration, so a patch can depend on one that is loaded later.
CHECK_ORDER = 100_000


class IWeaveDirective(Interface):
    """Register the patches of a weave file."""

    file = PathField(
        title="Weave file",
        description="An XML file with one <template> element per patch.",
        required=True,
    )


def weave_directive(_context, file):
    for patch in read_weave_file(file, _context.resolve, resolve_template):
        utility(_context, provides=IPatch, component=patch, name=patch.id)
        _context.action(None, check_patch, args=(patch,), order=CHECK_ORDER)


def resolve_template(inherit):
    """Return the path of the template ``package:name`` stands for.

    ``Products.CMFPlone:main_template`` is short for
    ``Products.CMFPlone:browser/templates/main_template.pt``.
    """
    package, _colon, name = inherit.partition(":")
    try:
        folder = Path(import_module(package).__path__[0]).resolve()
    except (ImportError, AttributeError, ValueError) as error:
        raise WeaveError(f"inherit={inherit!r}: there is no package {package!r}") from error
    if (folder / name).is_file():
        return str((folder / name).resolve())
    found = sorted(folder.rglob(f"{name}.pt")) if name and "/" not in name else []
    if len(found) == 1:
        return str(found[0].resolve())
    if found:
        paths = ", ".join(f"{package}:{path.relative_to(folder)}" for path in found)
        raise WeaveError(f"inherit={inherit!r} is ambiguous, use one of {paths}")
    raise WeaveError(f"inherit={inherit!r}: there is no such template")


def check_patch(patch):
    """Fail at startup when a patch does not fit, instead of when a page renders."""
    registered = patches_for(patch.template)
    if patch not in registered:
        # Another patch with the same id replaces it from an overrides.zcml.
        return
    text = read_template(patch.template)
    needed = _with_dependencies(patch, registered)
    try:
        program, _macros = cook_woven(patch.template, text, needed, getEngine(), "text/html")
        # Zope compiles leniently: an invalid expression fails only when it is rendered.
        program.template.strict = True
        program.template.cook(program.template.body)
    except WeaveError:
        raise
    except Exception as error:
        raise WeaveError(
            f"Patch {patch.id} ({patch.file}) makes {patch.template} invalid: {error}"
        ) from error
    if patch is registered[-1]:
        _warn_about_conflicts(patch.template, text, registered)


def _with_dependencies(patch, registered):
    needed = {patch.id}
    for candidate in reversed(registered):
        if candidate.id in needed:
            needed.update(candidate.depends)
    return [candidate for candidate in registered if candidate.id in needed]


def _warn_about_conflicts(template, text, patches):
    # Only a warning: the patches may belong to layers no site combines.
    try:
        weave(text, patches)
    except WeaveError as error:
        logger.warning(
            "The patches for %s do not fit together. A site where all of them are active "
            "cannot render the template. %s",
            template,
            error,
        )

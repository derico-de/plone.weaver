"""The ``plone:weave`` directive."""

import logging
from functools import cache
from importlib import import_module
from pathlib import Path

from Products.Five.browser.pagetemplatefile import getEngine
from zope.component.zcml import utility
from zope.configuration.fields import Path as PathField
from zope.interface import Interface

from plone.weaver.engine import all_patches
from plone.weaver.engine import changed_templates
from plone.weaver.engine import cook_woven
from plone.weaver.engine import extensions
from plone.weaver.engine import registered_patches
from plone.weaver.engine import select_patches
from plone.weaver.engine import template_file
from plone.weaver.engine import weave
from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError
from plone.weaver.jbot import override_files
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
    # Each directive has its own context, but all included files share the root.
    root = _context.stack[0].context
    if not hasattr(root, "weaver_resolve_template"):
        root.weaver_resolve_template = cache(resolve_template)
    _context.action(None, root.weaver_resolve_template.cache_clear)
    patches = read_weave_file(file, _context.resolve, root.weaver_resolve_template)
    for patch in patches:
        utility(_context, provides=IPatch, component=patch, name=patch.id)
        _context.action(None, check_patch, args=(patch,), order=CHECK_ORDER)
    _context.action(None, warn_about_conflicts, args=(patches,), order=CHECK_ORDER + 1)


def resolve_template(inherit):
    """Return the path of a template file and the name of a z3c.jbot override of it.

    ``Products.CMFPlone:main_template`` is short for
    ``Products.CMFPlone:browser/templates/main_template.pt``. A value without a
    colon is the id of a derived template, which has no override.
    """
    package, colon, name = inherit.partition(":")
    if not colon:
        return inherit, ""
    try:
        folder = Path(import_module(package).__path__[0]).resolve()
    except (ImportError, AttributeError, ValueError) as error:
        raise WeaveError(f"inherit={inherit!r}: there is no package {package!r}") from error
    path = _find_template(folder, name, inherit)
    relative = path.relative_to(folder).as_posix().replace("/", ".")
    return str(path.resolve()), f"{package}.{relative}"


def _find_template(folder, name, inherit):
    if (folder / name).is_file():
        return folder / name
    found = sorted(folder.rglob(f"{name}.pt")) if name and "/" not in name else []
    if len(found) == 1:
        return found[0]
    if found:
        package = inherit.partition(":")[0]
        paths = ", ".join(f"{package}:{path.relative_to(folder)}" for path in found)
        raise WeaveError(f"inherit={inherit!r} is ambiguous, use one of {paths}")
    raise WeaveError(f"inherit={inherit!r}: there is no such template")


def check_patch(patch):
    """Fail at startup when a patch does not fit, instead of when a page renders."""
    if patch not in registered_patches():
        # Another patch with the same id replaces it from an overrides.zcml.
        return
    text = read_template(template_file(patch.template))
    names = (patch.id if patch.mode == "primary" else patch.template,)
    needed = _with_dependencies(patch, extensions(names))
    try:
        program, _macros = cook_woven(
            names[0],
            text,
            select_patches(names, lambda candidate: candidate.id in needed),
            getEngine(),
            "text/html",
        )
        # Zope compiles leniently: an invalid expression fails only when it is rendered.
        program.template.strict = True
        program.template.cook(program.template.body)
    except WeaveError:
        raise
    except Exception as error:
        raise WeaveError(
            f"Patch {patch.id} ({patch.file}) makes {names[0]} invalid: {error}"
        ) from error


def _with_dependencies(patch, patches):
    needed = {patch.id}
    for candidate in reversed(patches):
        if candidate.id in needed:
            needed.update(candidate.depends)
    return needed


def warn_about_conflicts(patches):
    """Log where patches, or patches and z3c.jbot overrides, do not fit together.

    Only a warning: they may belong to browser layers that no site combines.
    """
    for template, override_name in changed_templates(patches):
        woven_patches = all_patches((template,))
        original = template_file(template)
        for path in [original, *override_files(override_name)]:
            try:
                weave(read_template(path), woven_patches)
            except WeaveError as error:
                logger.warning(
                    "Not all patches for %s fit together%s. "
                    "A site where all of them are active cannot render the template. %s",
                    template,
                    "" if path == original else f" with its z3c.jbot override {path}",
                    error,
                )

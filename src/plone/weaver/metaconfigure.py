"""The ``plone:weave`` and ``plone:weaverPage`` directives."""

import logging
from functools import cache
from importlib import import_module
from pathlib import Path

from AccessControl.security import getSecurityInfo
from Products.Five.browser.metaconfigure import page
from Products.Five.browser.metaconfigure import ViewMixinForTemplates
from Products.Five.browser.pagetemplatefile import getEngine
from zope.browserpage.metadirectives import IPageDirective
from zope.component import getGlobalSiteManager
from zope.component.zcml import utility
from zope.configuration.exceptions import ConfigurationError
from zope.configuration.fields import Path as PathField
from zope.interface import Interface
from zope.schema import TextLine

from plone.weaver.claims import Claim
from plone.weaver.claims import register_claims
from plone.weaver.engine import all_patches
from plone.weaver.engine import changed_templates
from plone.weaver.engine import check_woven
from plone.weaver.engine import extensions
from plone.weaver.engine import registered_patches
from plone.weaver.engine import select_patches
from plone.weaver.engine import sort_extensions
from plone.weaver.engine import template_file
from plone.weaver.engine import weave
from plone.weaver.interfaces import IPatch
from plone.weaver.interfaces import WeaveError
from plone.weaver.jbot import override_files
from plone.weaver.patch import PATCH_ID
from plone.weaver.patch import read_template
from plone.weaver.patch import read_weave_file
from plone.weaver.problems import Problem
from plone.weaver.problems import report
from plone.weaver.problems import skip_broken
from plone.weaver.template import DerivedTemplate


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
        root.weaver_checked_templates = set()
        root.weaver_claims = []
    _context.action(None, root.weaver_resolve_template.cache_clear)
    _context.action(None, _template_files.cache_clear)
    _context.action(None, root.weaver_checked_templates.clear)
    if skip_broken():
        patches = _claim_patches(_context, file, root)
        _context.action(None, skip_unmet_depends, args=(patches,), order=CHECK_ORDER - 1)
    else:
        patches = read_weave_file(file, _context.resolve, root.weaver_resolve_template)
        for patch in patches:
            utility(_context, provides=IPatch, component=patch, name=patch.id)
    for patch in patches:
        _context.action(None, check_or_skip_patch, args=(patch,), order=CHECK_ORDER)
    _context.action(
        None,
        warn_about_conflicts,
        args=(patches, root.weaver_checked_templates),
        order=CHECK_ORDER + 1,
    )


def _claim_patches(_context, file, root):
    """Return the readable patches of a weave file, and claim the ids of all its patches."""
    problems = []

    def skip(patch_id, error):
        problems.append(Problem(patch_id, str(file), error))

    patches = []
    try:
        patches = read_weave_file(file, _context.resolve, root.weaver_resolve_template, skip)
    except (OSError, ValueError) as error:
        skip("", str(error))

    _context.action(None, register_claims, args=(root.weaver_claims,))
    action = _context.actions[-1]
    for entry in [*patches, *problems]:
        if entry.id:
            root.weaver_claims.append(Claim(entry, _context.includepath, action))
        else:
            _context.action(None, report, args=(entry,))
    return patches


class IWeaverPageDirective(IPageDirective):
    """Register a browser page that renders a derived template."""

    template = TextLine(title="ID of a primary template", constraint=PATCH_ID.fullmatch)


def weaver_page(_context, name, template, class_=None, attribute="__call__", **options):
    if attribute != "__call__":
        error = "Attribute and template cannot be used together."
        if not skip_broken():
            raise ConfigurationError(error)
        problem = Problem(name, _context.info.file, f"Page {name} ({_context.info.file}): {error}")
        _context.action(None, report, args=(problem,))
        return
    # After the patches, because one of them can be skipped.
    _context.action(None, check_page, args=(name, template, _context.info), order=CHECK_ORDER + 1)

    # Five's SimpleViewClass requires a file, but its mixin works with any index.
    bases = (class_, ViewMixinForTemplates) if class_ else (ViewMixinForTemplates,)
    namespace = {"index": DerivedTemplate(template), **getSecurityInfo(bases[0])}
    view = type(f"WeaverPage for {name}", bases, namespace)
    page(_context, name=name, class_=view, **options)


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


@cache
def _template_files(folder):
    return sorted(folder.rglob("*.pt"))


def _find_template(folder, name, inherit):
    if (folder / name).is_file():
        return folder / name
    found = [path for path in _template_files(folder) if path.name == f"{name}.pt"]
    if len(found) == 1:
        return found[0]
    if found:
        package = inherit.partition(":")[0]
        paths = ", ".join(f"{package}:{path.relative_to(folder)}" for path in found)
        raise WeaveError(f"inherit={inherit!r} is ambiguous, use one of {paths}")
    raise WeaveError(f"inherit={inherit!r}: there is no such template")


def check_page(name, template, info):
    try:
        template_file(template)
    except WeaveError as error:
        if not skip_broken():
            raise
        file = getattr(info, "file", str(info))
        report(Problem(name, file, f"Page {name} ({file}) cannot be rendered: {error}"))


def skip_unmet_depends(patches):
    """Skip patches that would otherwise break every other patch of their template."""
    for template in dict.fromkeys(patch.template for patch in patches):
        _ordered, stuck = sort_extensions((template,))
        for patch in stuck:
            depends = ", ".join(patch.depends)
            skip_patch(
                patch, f"Patch {patch.id} ({patch.file}) has missing or circular depends: {depends}"
            )


def skip_patch(patch, error):
    """Unregister a patch together with the patches that need it."""
    if not getGlobalSiteManager().unregisterUtility(patch, IPatch, patch.id):
        return
    report(Problem(patch.id, patch.file, error))
    for other in registered_patches():
        if patch.id in other.depends or other.template == patch.id:
            skip_patch(other, f"Patch {other.id} ({other.file}) needs {patch.id}, which is skipped")


def check_or_skip_patch(patch):
    try:
        check_patch(patch)
    except WeaveError as error:
        if not skip_broken():
            raise
        skip_patch(patch, str(error))


def check_patch(patch):
    """Fail at startup when a patch does not fit, instead of when a page renders."""
    if patch not in registered_patches():
        # Another patch with the same id replaces it from an overrides.zcml.
        return
    text = read_template(template_file(patch.template))
    names = (patch.id if patch.mode == "primary" else patch.template,)
    needed = _with_dependencies(patch, extensions(names))
    try:
        check_woven(
            names[0],
            text,
            select_patches(names, lambda candidate: candidate.id in needed),
            getEngine(),
            "text/html",
        )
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


def warn_about_conflicts(patches, checked):
    """Log where patches, or patches and z3c.jbot overrides, do not fit together.

    Only a warning: they may belong to browser layers that no site combines.
    Templates in ``checked`` are skipped, because several weave files can change one.
    """
    registered = registered_patches()
    for template, override_name in changed_templates([p for p in patches if p in registered]):
        if template in checked:
            continue
        checked.add(template)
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

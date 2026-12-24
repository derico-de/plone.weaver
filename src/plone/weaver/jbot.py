"""Works with z3c.jbot, when it is installed.

jbot renders another file in place of a template. The file is named after the
original: ``browser/templates/main_template.pt`` in ``Products.CMFPlone``
becomes ``Products.CMFPlone.browser.templates.main_template.pt``.
"""

from zope.component import getGlobalSiteManager
from zope.interface import providedBy


try:
    from z3c.jbot.interfaces import ITemplateManager
    from z3c.jbot.manager import DEPRECATED_TEMPLATES_DICT
    from z3c.jbot.utility import getManagers
except ModuleNotFoundError:
    ITemplateManager = None
    DEPRECATED_TEMPLATES_DICT = {}


def current_name(file_name):
    """Return the present name of an override that is named after a moved template."""
    return DEPRECATED_TEMPLATES_DICT.get(file_name, file_name)


def override_files(override_name):
    """Return the files that replace a template on at least one browser layer."""
    if ITemplateManager is None or not override_name:
        return []
    managers = [
        registration.factory(None)
        for registration in getGlobalSiteManager().registeredAdapters()
        if registration.provided is ITemplateManager
    ]
    return sorted({
        manager.paths[override_name] for manager in managers if override_name in manager.paths
    })


def active_override(override_name, request):
    """Return the file that replaces a template on this request, or None."""
    if ITemplateManager is None or not override_name:
        return None
    paths = (manager.paths.get(override_name) for manager in getManagers(providedBy(request)))
    return next(filter(None, paths), None)

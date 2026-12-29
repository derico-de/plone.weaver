"""Shows the patched templates and the source that results from the patches."""

from urllib.parse import urlencode

from Products.Five.browser import BrowserView

from plone.weaver.engine import active_patches
from plone.weaver.engine import changed_templates
from plone.weaver.engine import derivation
from plone.weaver.engine import extensions
from plone.weaver.engine import registered_patches
from plone.weaver.engine import template_file
from plone.weaver.engine import weave
from plone.weaver.interfaces import WeaveError
from plone.weaver.jbot import active_override
from plone.weaver.patch import read_template
from plone.weaver.problems import reported_problems


class WeaverOverview(BrowserView):
    """A page without main_template, so it works while a patch breaks main_template."""

    def __call__(self):
        self.request.response.setHeader("X-Theme-Disabled", "1")
        return self.index()

    def _templates(self):
        """Return the patched and derived templates with the file each one renders."""
        files = {}
        for template, override_name in changed_templates(registered_patches()):
            if derivation((template,)) or extensions((template,)):
                override = active_override(override_name, self.request)
                files[template] = (override or template_file(template), override)
        return files

    def templates(self):
        for template, (_file, override) in self._templates().items():
            active = active_patches((template,), self.request)
            derived = derivation((template,))
            yield {
                "name": template,
                "derived_from": derived.template if derived else "",
                "override": override,
                "source_url": f"?{urlencode({'template': template})}#source",
                "patches": [
                    {
                        "id": patch.id,
                        "layer": patch.layer.__identifier__ if patch.layer else "",
                        "file": patch.file,
                        "active": patch in active,
                    }
                    for patch in [*([derived] if derived else []), *extensions((template,))]
                ],
            }

    def problems(self):
        return reported_problems()

    def woven(self):
        """Return the woven source of the requested template as numbered lines."""
        template = self.request.form.get("template")
        if template not in self._templates():
            return None
        file, _override = self._templates()[template]
        try:
            text = weave(read_template(file), active_patches((template,), self.request))
        except WeaveError as error:
            return {"name": template, "error": str(error), "lines": []}
        return {"name": template, "error": "", "lines": list(enumerate(text.splitlines(), 1))}

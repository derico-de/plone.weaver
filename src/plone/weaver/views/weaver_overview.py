"""Shows the patched templates and the source that results from the patches."""

from urllib.parse import urlencode

from Products.Five.browser import BrowserView

from plone.weaver.engine import active_patches
from plone.weaver.engine import patches_for
from plone.weaver.engine import registered_patches
from plone.weaver.engine import weave
from plone.weaver.interfaces import WeaveError
from plone.weaver.patch import read_template


class WeaverOverview(BrowserView):
    """A page without main_template, so it works while a patch breaks main_template."""

    def __call__(self):
        self.request.response.setHeader("X-Theme-Disabled", "1")
        return self.index()

    def templates(self):
        for path in sorted({patch.template for patch in registered_patches()}):
            active = active_patches(path, self.request)
            yield {
                "path": path,
                "source_url": f"?{urlencode({'template': path})}#source",
                "patches": [
                    {
                        "id": patch.id,
                        "layer": patch.layer.__identifier__ if patch.layer else "",
                        "file": patch.file,
                        "active": patch in active,
                    }
                    for patch in patches_for(path)
                ],
            }

    def woven(self):
        """Return the woven source of the requested template as numbered lines."""
        path = self.request.form.get("template")
        if path not in {patch.template for patch in registered_patches()}:
            return None
        try:
            text = weave(read_template(path), active_patches(path, self.request))
        except WeaveError as error:
            return {"path": path, "error": str(error), "lines": []}
        return {"path": path, "error": "", "lines": list(enumerate(text.splitlines(), 1))}

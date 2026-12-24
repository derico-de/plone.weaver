"""WeaverOverview browser view.

Shows the patched templates and their woven source
"""
from Products.Five.browser import BrowserView


class WeaverOverview(BrowserView):
    """Shows the patched templates and their woven source"""

    # If you need to override the template registered in configure.zcml:
    # index = ViewPageTemplateFile("weaver_overview.pt")

    def __call__(self):
        return self.index()

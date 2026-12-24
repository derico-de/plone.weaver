"""Page templates that exist only as a patch with mode primary."""

from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile

from plone.weaver.engine import template_file
from plone.weaver.engine import WeavingProgram


class DerivedTemplate(ViewPageTemplateFile):
    """Use a derived template in a view, like a ``ViewPageTemplateFile``.

    ``index = DerivedTemplate("my.shop.cards")`` renders the template that
    ``<template id="my.shop.cards" mode="primary" ...>`` defines.
    """

    def __init__(self, template_id, content_type="text/html"):
        self.template_id = template_id
        self.content_type = content_type

    @property
    def filename(self):
        # Looked up late: views are imported before the patches are registered.
        return self.__dict__.get("_filename_override") or template_file(self.template_id)

    @filename.setter
    def filename(self, value):
        # z3c.jbot assigns the file that replaces the original.
        self.__dict__["_filename_override"] = value

    def _cook(self):
        # Not through the engine utility, which would render the original if it is not ours.
        self._v_errors = ()
        self._v_program, self._v_macros = WeavingProgram.cook(
            self.template_id, self._text, self.pt_getEngine(), self.content_type
        )
        self._v_cooked = 1

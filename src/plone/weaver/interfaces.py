"""Interfaces and exceptions of plone.weaver."""

from zope.interface import Attribute
from zope.interface import Interface


class IPatch(Interface):
    """One ``<template>`` record of a weave file, registered as a named utility."""

    id = Attribute("Dotted name, unique across all add-ons")
    mode = Attribute("'extension' changes the template, 'primary' derives a new one from it")
    template = Attribute("Absolute path of the template file, or the id of a derived template")
    override_name = Attribute("File name of a z3c.jbot override of the template file")
    layer = Attribute("Browser layer the patch is limited to, or None for every site")
    depends = Attribute("Ids of the patches applied before this one")
    operations = Attribute("The operations, in the order they are applied")
    file = Attribute("Path of the weave file the patch comes from")


class IProblem(Interface):
    """An error in a patch, a weave file or a page that Plone started without."""

    id = Attribute("Id of the patch or name of the page, empty for a whole weave file")
    file = Attribute("Path of the weave file or ZCML file with the error")
    error = Attribute("The error message")


class WeaveError(ValueError):
    """A patch is written wrongly or does not fit the template it patches."""

"""Testing setup for plone.weaver."""

import os

import plone.weaver
from plone.app.testing import FunctionalTesting
from plone.app.testing import IntegrationTesting
from plone.app.testing import PloneSandboxLayer


class PloneWeaverLayer(PloneSandboxLayer):
    """Plone with the weaving engine and no patches."""

    def setUpZope(self, app, configurationContext):
        # Compile .po -> .mo so add-on translations load during tests.
        os.environ.setdefault("zope_i18n_compile_mo_files", "true")
        self.loadZCML(package=plone.weaver)
        self.loadZCML("overrides.zcml", package=plone.weaver)


FIXTURE = PloneWeaverLayer()

INTEGRATION_TESTING = IntegrationTesting(
    bases=(FIXTURE,),
    name="PloneWeaverLayer:IntegrationTesting",
)

FUNCTIONAL_TESTING = FunctionalTesting(
    bases=(FIXTURE,),
    name="PloneWeaverLayer:FunctionalTesting",
)

"""Test layers with an add-on that patches the stock templates."""

from plone.app.testing import FunctionalTesting
from plone.app.testing import IntegrationTesting
from plone.app.testing import PloneSandboxLayer
from plone.weaver.testing import FIXTURE
from plone.weaver.tests import addon


class PatchedLayer(PloneSandboxLayer):
    defaultBases = (FIXTURE,)

    def setUpZope(self, app, configurationContext):
        self.loadZCML(package=addon)


PATCHED_FIXTURE = PatchedLayer()
INTEGRATION_TESTING = IntegrationTesting(bases=(PATCHED_FIXTURE,), name="Patched:Integration")
FUNCTIONAL_TESTING = FunctionalTesting(bases=(PATCHED_FIXTURE,), name="Patched:Functional")

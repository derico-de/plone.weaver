"""Test layers with an add-on that patches the stock templates."""

from z3c.jbot.patches import registry

from plone.app.testing import FunctionalTesting
from plone.app.testing import IntegrationTesting
from plone.app.testing import PloneSandboxLayer
from plone.weaver.testing import FIXTURE
from plone.weaver.tests import addon


class PatchedLayer(PloneSandboxLayer):
    defaultBases = (FIXTURE,)

    def setUpZope(self, app, configurationContext):
        self.loadZCML(package=addon)


class JbotLayer(PloneSandboxLayer):
    defaultBases = (FIXTURE,)

    def setUpZope(self, app, configurationContext):
        self.loadZCML("jbot.zcml", package=addon)
        self.loadZCML(package=addon)

    def tearDownZope(self, app):
        # jbot keeps the replaced templates in a module global.
        registry.clear()


PATCHED_FIXTURE = PatchedLayer()
JBOT_FIXTURE = JbotLayer()
INTEGRATION_TESTING = IntegrationTesting(bases=(PATCHED_FIXTURE,), name="Patched:Integration")
FUNCTIONAL_TESTING = FunctionalTesting(bases=(PATCHED_FIXTURE,), name="Patched:Functional")
JBOT_TESTING = IntegrationTesting(bases=(JBOT_FIXTURE,), name="Jbot:Integration")

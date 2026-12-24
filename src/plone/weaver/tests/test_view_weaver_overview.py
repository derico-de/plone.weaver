"""Tests for WeaverOverview view."""
import pytest
from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID
from zope.component import getMultiAdapter
from zope.interface import alsoProvides
from zope.publisher.browser import TestRequest

from plone.weaver.interfaces import IPloneWeaverLayer
from plone.weaver.testing import INTEGRATION_TESTING


class TestViewWeaverOverview:
    """Test WeaverOverview view."""

    layer = INTEGRATION_TESTING

    def _make_request(self):
        """A request carrying the addon browser layer."""
        request = TestRequest()
        alsoProvides(request, IPloneWeaverLayer)
        return request

    @pytest.fixture(autouse=True)
    def _setup(self, integration):
        self.portal = integration["portal"]
        setRoles(self.portal, TEST_USER_ID, ["Manager"])
        # View is registered for the Plone site root.
        self.context = self.portal

    def test_view_registered(self):
        """Test view is registered."""
        request = self._make_request()
        view = getMultiAdapter(
            (self.context, request),
            name="weaver-overview",
        )
        assert view is not None

    def test_view_name(self):
        """Test view __name__."""
        request = self._make_request()
        view = getMultiAdapter(
            (self.context, request),
            name="weaver-overview",
        )
        assert view.__name__ == "weaver-overview"

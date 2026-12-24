"""Pytest configuration for plone.weaver tests."""

import pytest
from pytest_plone import fixtures_factory

from plone.testing import zca
from plone.weaver.tests.layers import FUNCTIONAL_TESTING
from plone.weaver.tests.layers import INTEGRATION_TESTING
from plone.weaver.tests.layers import JBOT_TESTING


globals().update(
    fixtures_factory((
        (INTEGRATION_TESTING, "integration"),
        (FUNCTIONAL_TESTING, "functional"),
        (JBOT_TESTING, "jbot"),
    ))
)


@pytest.fixture
def component_registry():
    """A component registry of its own, so a test can register patches."""
    yield zca.pushGlobalRegistry()
    zca.popGlobalRegistry()

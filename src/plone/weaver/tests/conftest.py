"""Pytest configuration for plone.weaver tests."""
from pytest_plone import fixtures_factory

from plone.weaver.testing import FUNCTIONAL_TESTING
from plone.weaver.testing import INTEGRATION_TESTING


globals().update(
    fixtures_factory(
        (
            (INTEGRATION_TESTING, "integration"),
            (FUNCTIONAL_TESTING, "functional"),
        )
    )
)

"""Lets Plone start without the patches that have errors, when asked to."""

import logging
import os
from dataclasses import dataclass

from zope.component import getGlobalSiteManager
from zope.interface import implementer

from plone.weaver.interfaces import IProblem


logger = logging.getLogger("plone.weaver")

SKIP_BROKEN = "PLONE_WEAVER_SKIP_BROKEN"


@implementer(IProblem)
@dataclass(frozen=True)
class Problem:
    """See ``IProblem``."""

    id: str
    file: str
    error: str


def skip_broken():
    return os.environ.get(SKIP_BROKEN, "").strip().lower() in ("1", "true", "yes", "on")


def report(problem):
    """Log a problem and keep it for the overview page."""
    logger.error("Skipped because %s is set: %s", SKIP_BROKEN, problem.error)
    name = f"{problem.file} {problem.id} {problem.error}"
    getGlobalSiteManager().registerUtility(problem, IProblem, name=name)


def reported_problems():
    problems = [problem for _name, problem in getGlobalSiteManager().getUtilitiesFor(IProblem)]
    return sorted(problems, key=lambda problem: (problem.file, problem.id))

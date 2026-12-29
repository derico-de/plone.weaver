"""Chooses one patch per id like ZCML does, but reports a conflict instead of stopping."""

from dataclasses import dataclass

from zope.component import getGlobalSiteManager

from plone.weaver.interfaces import IPatch
from plone.weaver.problems import Problem
from plone.weaver.problems import report


@dataclass(frozen=True, eq=False)
class Claim:
    """A patch, or the problem found in its place, with the ZCML files that lead to it."""

    entry: object
    written_path: tuple
    action: dict

    @property
    def path(self):
        # includeOverrides moves its actions up to the including file after they are added.
        return self.action["includepath"]

    def is_replaced_by(self, other):
        if _is_below(self.path, other.path):
            return True
        both_moved = self.path != self.written_path and other.path != other.written_path
        same_place = both_moved and self.path == other.path
        return same_place and _is_below(self.written_path, other.written_path)


def _is_below(path, parent):
    return len(path) > len(parent) and path[: len(parent)] == parent


def register_claims(claims):
    """Register one patch for each id and report the ones that conflict with it."""
    by_id = {}
    for claim in claims:
        by_id.setdefault(claim.entry.id, []).append(claim)
    # Every weave directive runs this, but the first run handles all claims.
    claims.clear()
    for same_id in by_id.values():
        _register_first(
            claim.entry
            for claim in same_id
            if not any(claim.is_replaced_by(other) for other in same_id)
        )


def _register_first(entries):
    used = None
    for entry in sorted(entries, key=lambda entry: not IPatch.providedBy(entry)):
        if not IPatch.providedBy(entry):
            report(entry)
        elif used is None:
            used = entry
            getGlobalSiteManager().registerUtility(entry, IPatch, entry.id)
        else:
            error = f"Patch {entry.id} ({entry.file}) has an id that is already used in {used.file}"
            report(Problem(entry.id, entry.file, error))

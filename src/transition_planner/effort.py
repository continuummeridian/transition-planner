"""Effort estimation rules.

Effort is estimated in person-days for one requirement delta applied to one
exposed item. The defaults are a starting point, not an industry benchmark:
calibrate them against your own completed transitions.
"""

from __future__ import annotations

from collections.abc import Mapping

from .model import ChangeCategory, ExposedItem, Impact, ItemKind, RequirementDelta

# Base effort by change category (person-days) for an item of medium impact.
BASE_BY_CATEGORY: dict[ChangeCategory, float] = {
    ChangeCategory.ADDED: 3.0,
    ChangeCategory.MODIFIED: 2.0,
    ChangeCategory.REMOVED: 0.5,
    ChangeCategory.CLARIFIED: 0.25,
}

# Multiplier by kind of exposed item.
KIND_FACTOR: dict[ItemKind, float] = {
    ItemKind.ASSET: 1.5,
    ItemKind.CONTRACT: 1.0,
    ItemKind.PROCEDURE: 0.75,
    ItemKind.SUPPLIER: 1.25,
    ItemKind.TRAINING: 0.5,
    ItemKind.SYSTEM: 1.25,
}

IMPACT_FACTOR: dict[Impact, float] = {
    Impact.LOW: 0.5,
    Impact.MEDIUM: 1.0,
    Impact.HIGH: 1.75,
    Impact.CRITICAL: 2.5,
}


class EffortModel:
    """Configurable rule table for effort estimates."""

    def __init__(
        self,
        base: Mapping[ChangeCategory, float] | None = None,
        kind: Mapping[ItemKind, float] | None = None,
        impact: Mapping[Impact, float] | None = None,
        minimum: float = 0.25,
    ) -> None:
        self.base = dict(BASE_BY_CATEGORY, **(base or {}))
        self.kind = dict(KIND_FACTOR, **(kind or {}))
        self.impact = dict(IMPACT_FACTOR, **(impact or {}))
        self.minimum = minimum

    def estimate(self, delta: RequirementDelta, item: ExposedItem) -> float:
        raw = self.base[delta.category] * self.kind[item.kind] * self.impact[delta.impact]
        # Round to the nearest quarter day; planners rarely want more precision.
        return max(self.minimum, round(raw * 4) / 4)

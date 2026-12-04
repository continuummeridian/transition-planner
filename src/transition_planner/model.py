"""Domain model for a standards transition case."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ChangeCategory(str, Enum):
    ADDED = "added"  # a new requirement
    MODIFIED = "modified"  # an existing requirement now asks for something different
    REMOVED = "removed"  # a requirement no longer applies
    CLARIFIED = "clarified"  # wording changed, intent unchanged


class Impact(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def weight(self) -> float:
        return {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}[self.value]


class ItemKind(str, Enum):
    ASSET = "asset"
    CONTRACT = "contract"
    PROCEDURE = "procedure"
    SUPPLIER = "supplier"
    TRAINING = "training"
    SYSTEM = "system"


@dataclass(frozen=True)
class RequirementDelta:
    """One requirement-level difference between the old and the new edition."""

    ref: str  # requirement or clause reference, e.g. "4.2"
    category: ChangeCategory
    impact: Impact
    summary: str  # the organisation's own paraphrase
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExposedItem:
    """Something the organisation owns or runs that depends on the edition."""

    id: str
    kind: ItemKind
    name: str
    criticality: float = 0.5  # 0..1
    requirements: tuple[str, ...] = ()  # delta refs that touch this item; empty = all
    owner: str = ""


@dataclass
class Case:
    """A complete transition case: from one edition to another for one organisation."""

    name: str
    from_edition: str
    to_edition: str
    deadline: date | None
    deltas: list[RequirementDelta] = field(default_factory=list)
    items: list[ExposedItem] = field(default_factory=list)

    def items_for(self, delta: RequirementDelta) -> list[ExposedItem]:
        return [i for i in self.items if not i.requirements or delta.ref in i.requirements]

    @property
    def total_criticality(self) -> float:
        return sum(i.criticality for i in self.items) or 1.0


@dataclass
class Task:
    """A unit of migration work for one requirement on one exposed item."""

    id: str
    title: str
    delta: RequirementDelta
    item: ExposedItem
    effort_days: float
    priority_score: float = 0.0
    start: date | None = None
    finish: date | None = None
    depends_on: list[str] = field(default_factory=list)

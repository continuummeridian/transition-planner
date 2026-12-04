"""Task generation, priority scoring and capacity-aware scheduling."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from .effort import EffortModel
from .model import Case, ChangeCategory, Task

WORKING_DAYS_PER_WEEK = 5


def add_working_days(start: date, days: float) -> date:
    """Return the date on which ``days`` working days of effort, begun on ``start``, finish."""
    whole = max(0, math.ceil(days) - 1)
    d = start
    while d.weekday() >= 5:
        d += timedelta(days=1)
    while whole > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            whole -= 1
    return d


def next_working_day(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


@dataclass(frozen=True)
class Weights:
    impact: float = 0.45
    exposure: float = 0.30
    deadline: float = 0.25

    def __post_init__(self) -> None:
        total = self.impact + self.exposure + self.deadline
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"weights must sum to 1.0 (got {total:.3f})")


@dataclass
class Plan:
    case: Case
    start: date
    tasks: list[Task] = field(default_factory=list)
    capacity_per_week: float = 5.0

    @property
    def total_effort(self) -> float:
        return round(sum(t.effort_days for t in self.tasks), 2)

    @property
    def finish(self) -> date | None:
        return max((t.finish for t in self.tasks if t.finish), default=None)

    @property
    def fits_deadline(self) -> bool:
        if self.case.deadline is None or self.finish is None:
            return True
        return self.finish <= self.case.deadline

    @property
    def late_tasks(self) -> list[Task]:
        if self.case.deadline is None:
            return []
        return [t for t in self.tasks if t.finish and t.finish > self.case.deadline]

    def summary(self) -> str:
        dl = self.case.deadline.isoformat() if self.case.deadline else "none"
        fin = self.finish.isoformat() if self.finish else "-"
        verdict = "fits the transition window" if self.fits_deadline else "OVERRUNS the transition window"
        return (
            f"{self.case.name}: {len(self.tasks)} tasks, {self.total_effort} person-days, "
            f"finish {fin} vs deadline {dl} – {verdict}"
        )


class Planner:
    """Generate, score and schedule migration tasks for a :class:`Case`."""

    def __init__(
        self,
        effort_model: EffortModel | None = None,
        weights: Weights | None = None,
        capacity_per_week: float = 5.0,
    ) -> None:
        if capacity_per_week <= 0:
            raise ValueError("capacity_per_week must be positive")
        self.effort = effort_model or EffortModel()
        self.weights = weights or Weights()
        self.capacity_per_week = capacity_per_week

    # -------------------------------------------------------------- generate
    def generate(self, case: Case) -> list[Task]:
        tasks: list[Task] = []
        for d in case.deltas:
            for item in case.items_for(d):
                tid = f"{d.ref}@{item.id}"
                verb = {
                    ChangeCategory.ADDED: "Implement new requirement",
                    ChangeCategory.MODIFIED: "Update for changed requirement",
                    ChangeCategory.REMOVED: "Retire obsolete requirement",
                    ChangeCategory.CLARIFIED: "Review clarified wording",
                }[d.category]
                tasks.append(
                    Task(
                        id=tid,
                        title=f"{verb} {d.ref} – {item.name}",
                        delta=d,
                        item=item,
                        effort_days=self.effort.estimate(d, item),
                    )
                )
        return tasks

    # ----------------------------------------------------------------- score
    def score(self, case: Case, tasks: list[Task], start: date) -> None:
        total_effort = sum(t.effort_days for t in tasks) or 1.0
        if case.deadline:
            window_days = max(1, (case.deadline - start).days * WORKING_DAYS_PER_WEEK / 7)
            needed_days = total_effort / (self.capacity_per_week / WORKING_DAYS_PER_WEEK)
            pressure = min(1.0, needed_days / window_days)
        else:
            pressure = 0.0
        for t in tasks:
            exposure = t.item.criticality / max(case.total_criticality, 1e-9)
            exposure = min(1.0, exposure * len(case.items))  # normalise: average item -> 1.0
            raw = (
                self.weights.impact * t.delta.impact.weight
                + self.weights.exposure * min(1.0, exposure)
                + self.weights.deadline * pressure
            )
            t.priority_score = round(100 * raw, 1)

    # -------------------------------------------------------------- schedule
    def schedule(self, tasks: list[Task], start: date) -> None:
        """Greedy list scheduling: highest priority first, parallel up to capacity.

        Capacity is expressed in person-days per week; with capacity ``c`` the
        planner runs ``ceil(c / 5)`` parallel lanes, each progressing at
        ``c / ceil(c / 5)`` person-days per working week.
        """
        lanes = max(1, math.ceil(self.capacity_per_week / WORKING_DAYS_PER_WEEK))
        rate_per_day = (self.capacity_per_week / lanes) / WORKING_DAYS_PER_WEEK
        lane_free = [start] * lanes
        done: dict[str, date] = {}
        for t in sorted(tasks, key=lambda t: (-t.priority_score, t.id)):
            ready = max([done[d] for d in t.depends_on if d in done], default=None)
            lane = min(range(lanes), key=lambda i: lane_free[i])
            begin = lane_free[lane]
            if ready and ready >= begin:
                begin = next_working_day(ready)
            calendar_days = t.effort_days / rate_per_day
            t.start = add_working_days(begin, 1)
            t.finish = add_working_days(begin, calendar_days)
            lane_free[lane] = next_working_day(t.finish)
            done[t.id] = t.finish

    # ------------------------------------------------------------------ plan
    def plan(self, case: Case, start: date) -> Plan:
        tasks = self.generate(case)
        self.score(case, tasks, start)
        self.schedule(tasks, start)
        tasks.sort(key=lambda t: (-t.priority_score, t.start or start, t.id))
        return Plan(case=case, start=start, tasks=tasks, capacity_per_week=self.capacity_per_week)

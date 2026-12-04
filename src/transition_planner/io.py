"""Load cases from YAML and render plans."""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from .model import Case, ChangeCategory, ExposedItem, Impact, ItemKind, RequirementDelta
from .planner import Plan


class CaseLoadError(ValueError):
    pass


def _enum(cls, value, where):
    try:
        return cls(str(value).lower())
    except ValueError as exc:
        allowed = ", ".join(m.value for m in cls)
        raise CaseLoadError(f"{where}: {value!r} is not one of {allowed}") from exc


def parse_case(data: dict[str, Any]) -> Case:
    for key in ("name", "from", "to"):
        if key not in data:
            raise CaseLoadError(f"case is missing '{key}'")
    deadline = data.get("deadline")
    if isinstance(deadline, str):
        deadline = date.fromisoformat(deadline)
    deltas = []
    for i, d in enumerate(data.get("deltas", []) or []):
        w = f"deltas[{i}]"
        deltas.append(
            RequirementDelta(
                ref=str(d["ref"]),
                category=_enum(ChangeCategory, d.get("category", "modified"), w),
                impact=_enum(Impact, d.get("impact", "medium"), w),
                summary=str(d.get("summary", "")),
                tags=tuple(d.get("tags", []) or []),
            )
        )
    refs = {d.ref for d in deltas}
    items = []
    for i, it in enumerate(data.get("items", []) or []):
        w = f"items[{i}]"
        reqs = tuple(str(r) for r in it.get("requirements", []) or [])
        unknown = set(reqs) - refs
        if unknown:
            raise CaseLoadError(f"{w}: references unknown requirement(s) {sorted(unknown)}")
        crit = float(it.get("criticality", 0.5))
        if not 0 <= crit <= 1:
            raise CaseLoadError(f"{w}: criticality must be between 0 and 1")
        items.append(
            ExposedItem(
                id=str(it["id"]),
                kind=_enum(ItemKind, it.get("kind", "asset"), w),
                name=str(it.get("name", it["id"])),
                criticality=crit,
                requirements=reqs,
                owner=str(it.get("owner", "")),
            )
        )
    return Case(
        name=str(data["name"]),
        from_edition=str(data["from"]),
        to_edition=str(data["to"]),
        deadline=deadline,
        deltas=deltas,
        items=items,
    )


def load_case(path: str | Path) -> Case:
    return parse_case(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})


# --------------------------------------------------------------------- render
def to_markdown(plan: Plan, top: int = 15) -> str:
    c = plan.case
    lines = [
        f"# Transition plan: {c.from_edition} → {c.to_edition}",
        "",
        f"**Case:** {c.name}  ",
        f"**Plan start:** {plan.start.isoformat()}  ",
        f"**Transition deadline:** {c.deadline.isoformat() if c.deadline else 'not set'}  ",
        f"**Capacity:** {plan.capacity_per_week:g} person-days per week",
        "",
        "## Summary",
        "",
        plan.summary(),
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Requirement changes | {len(c.deltas)} |",
        f"| Exposed items | {len(c.items)} |",
        f"| Tasks | {len(plan.tasks)} |",
        f"| Total effort (person-days) | {plan.total_effort} |",
        f"| Planned finish | {plan.finish.isoformat() if plan.finish else '-'} |",
        f"| Tasks finishing after deadline | {len(plan.late_tasks)} |",
        "",
        f"## Top {min(top, len(plan.tasks))} tasks by priority",
        "",
        "| Priority | Task | Impact | Owner | Effort (d) | Start | Finish |",
        "|---:|---|---|---|---:|---|---|",
    ]
    for t in plan.tasks[:top]:
        lines.append(
            f"| {t.priority_score} | {t.title} | {t.delta.impact.value} | {t.item.owner or '-'} | "
            f"{t.effort_days:g} | {t.start} | {t.finish} |"
        )
    if plan.late_tasks:
        lines += ["", "## Tasks at risk", ""]
        for t in plan.late_tasks:
            lines.append(f"- **{t.title}** finishes {t.finish}, after the deadline")
    return "\n".join(lines) + "\n"


def to_gantt(plan: Plan) -> str:
    c = plan.case
    lines = [
        "gantt",
        f"  title {c.from_edition} to {c.to_edition}",
        "  dateFormat YYYY-MM-DD",
        "  excludes weekends",
    ]
    by_owner: dict[str, list] = {}
    for t in sorted(plan.tasks, key=lambda t: (t.start, t.id)):
        by_owner.setdefault(t.item.owner or "Unassigned", []).append(t)
    for owner, ts in by_owner.items():
        lines.append(f"  section {owner}")
        for t in ts:
            crit = "crit, " if t.delta.impact.value in ("high", "critical") else ""
            label = t.title.replace(":", " ")
            lines.append(f"    {label} :{crit}{t.start}, {t.finish}")
    if c.deadline:
        lines += ["  section Deadline", f"    Transition window closes :milestone, {c.deadline}, 0d"]
    return "\n".join(lines) + "\n"


def to_csv(plan: Plan) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(
        [
            "id",
            "title",
            "requirement",
            "category",
            "impact",
            "item",
            "owner",
            "effort_days",
            "priority",
            "start",
            "finish",
        ]
    )
    for t in plan.tasks:
        w.writerow(
            [
                t.id,
                t.title,
                t.delta.ref,
                t.delta.category.value,
                t.delta.impact.value,
                t.item.id,
                t.item.owner,
                t.effort_days,
                t.priority_score,
                t.start,
                t.finish,
            ]
        )
    return buf.getvalue()


def to_json(plan: Plan) -> str:
    return json.dumps(
        {
            "case": plan.case.name,
            "from": plan.case.from_edition,
            "to": plan.case.to_edition,
            "deadline": plan.case.deadline.isoformat() if plan.case.deadline else None,
            "start": plan.start.isoformat(),
            "total_effort": plan.total_effort,
            "finish": plan.finish.isoformat() if plan.finish else None,
            "fits_deadline": plan.fits_deadline,
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "priority": t.priority_score,
                    "effort_days": t.effort_days,
                    "start": t.start.isoformat() if t.start else None,
                    "finish": t.finish.isoformat() if t.finish else None,
                }
                for t in plan.tasks
            ],
        },
        indent=2,
    )

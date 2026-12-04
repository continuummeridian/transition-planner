# transition-planner

**Turn a change in a technical standard into a prioritised, scheduled migration plan.**

When a standard your organisation relies on is revised, someone has to work out *what actually changes for us, how much work it is, and what must happen before the transition window closes*. `transition-planner` makes that analysis explicit, repeatable and reviewable.

It is part of the open tooling published by [Continuum Meridian Ventures Limited](https://continuummeridian.com) through its Standards Transition Intelligence (STI) practice, and pairs naturally with [`standards-graph`](https://github.com/continuummeridian/standards-graph).

## What it does

```
  change set            exposure                    plan
  ───────────           ─────────────               ──────────────────────────
  requirement deltas ─┐ assets, contracts,  ─┐      prioritised tasks
  (added / modified / ├─ procedures, suppliers├──►  capacity-aware schedule
   removed / clarified)│ that use the edition │     risk-ranked report (Markdown)
                       │                      │     Mermaid Gantt chart
  transition deadline ─┘                    ──┘     CSV for project tools
```

1. **Describe the change.** List requirement-level deltas between the old and new edition, each with a category (`added`, `modified`, `removed`, `clarified`) and an impact level.
2. **Describe your exposure.** Record which of your assets, contracts, procedures or suppliers depend on the edition, and which requirements touch them.
3. **Plan.** The planner generates tasks, estimates effort from configurable rules, scores priority from impact × exposure × deadline pressure, and schedules work against your team's capacity.

## Quick start

```bash
pip install -e ".[dev]"
tp plan examples/ex100-2024.yaml --start 2026-01-05 --capacity 3 --format markdown
tp plan examples/ex100-2024.yaml --start 2026-01-05 --format gantt > plan.mmd
```

```python
from datetime import date
from transition_planner import load_case, Planner

case = load_case("examples/ex100-2024.yaml")
plan = Planner(capacity_per_week=3).plan(case, start=date(2026, 1, 5))

print(plan.summary())
for task in plan.tasks[:5]:
    print(task.priority_score, task.title, task.start, "→", task.finish)
print("Fits before deadline:", plan.fits_deadline)
```

## Priority scoring

Each task receives a score in `[0, 100]`:

```
score = 100 × (w_i · impact + w_e · exposure + w_d · deadline_pressure)
```

- **impact** – from the requirement delta: `low` 0.25, `medium` 0.5, `high` 0.75, `critical` 1.0
- **exposure** – share of the organisation's exposed items the task touches, weighted by item criticality
- **deadline pressure** – rises from 0 to 1 as the remaining window shrinks relative to estimated effort

Weights default to `0.45 / 0.30 / 0.25` and are configurable. The scoring is deliberately simple and transparent so that a reviewer can challenge it.

## Effort rules

Effort (in person-days) is estimated per task from the change category and the kind of exposed item, using a rule table you can override. See [`docs/effort-model.md`](docs/effort-model.md).

## Output

- `markdown` – an executive summary, risk table and task list ready to paste into a report
- `gantt` – a Mermaid Gantt chart
- `csv` – for import into project management tools
- `json` – for anything else

## Licence

Apache 2.0. © 2026 Continuum Meridian Ventures Limited, registered in England and Wales, company number 17570258.

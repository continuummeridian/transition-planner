from datetime import date
from pathlib import Path

import pytest

from transition_planner import (
    CaseLoadError,
    ChangeCategory,
    EffortModel,
    ExposedItem,
    Impact,
    ItemKind,
    Planner,
    RequirementDelta,
    Weights,
    add_working_days,
    load_case,
    parse_case,
    to_csv,
    to_gantt,
    to_json,
    to_markdown,
)
from transition_planner.cli import main

EX = Path(__file__).resolve().parents[1] / "examples" / "ex100-2024.yaml"
START = date(2026, 1, 5)  # a Monday


@pytest.fixture()
def case():
    return load_case(EX)


def test_case_loads(case):
    assert case.from_edition == "EX-100:2018"
    assert len(case.deltas) == 5
    assert len(case.items) == 5


def test_items_for_delta(case):
    d = next(d for d in case.deltas if d.ref == "4.2")
    assert {i.id for i in case.items_for(d)} == {
        "FW-LINING-FRAMEWORK",
        "PROC-INSTALL-07",
        "SYS-AMS",
        "TRN-INSTALLERS",
    }


def test_task_generation_count(case):
    tasks = Planner().generate(case)
    expected = sum(len(case.items_for(d)) for d in case.deltas)
    assert len(tasks) == expected == 11


def test_effort_estimates():
    m = EffortModel()
    d = RequirementDelta("1", ChangeCategory.ADDED, Impact.CRITICAL, "x")
    asset = ExposedItem("a", ItemKind.ASSET, "A")
    assert m.estimate(d, asset) == 11.25  # 3.0 * 1.5 * 2.5
    clar = RequirementDelta("2", ChangeCategory.CLARIFIED, Impact.LOW, "y")
    assert m.estimate(clar, ExposedItem("t", ItemKind.TRAINING, "T")) == 0.25  # floored at minimum


def test_effort_overrides():
    m = EffortModel(base={ChangeCategory.ADDED: 10})
    d = RequirementDelta("1", ChangeCategory.ADDED, Impact.MEDIUM, "x")
    assert m.estimate(d, ExposedItem("c", ItemKind.CONTRACT, "C")) == 10


def test_scores_in_range_and_ordered(case):
    plan = Planner().plan(case, START)
    scores = [t.priority_score for t in plan.tasks]
    assert all(0 <= s <= 100 for s in scores)
    assert scores == sorted(scores, reverse=True)
    assert plan.tasks[0].delta.impact is Impact.CRITICAL


def test_schedule_is_consistent(case):
    plan = Planner(capacity_per_week=5).plan(case, START)
    for t in plan.tasks:
        assert t.start is not None and t.finish is not None
        assert t.start <= t.finish
        assert t.start.weekday() < 5 and t.finish.weekday() < 5


def test_more_capacity_finishes_sooner(case):
    slow = Planner(capacity_per_week=2).plan(case, START)
    fast = Planner(capacity_per_week=10).plan(case, START)
    assert fast.finish < slow.finish
    assert fast.total_effort == slow.total_effort


def test_deadline_fit(case):
    assert Planner(capacity_per_week=10).plan(case, START).fits_deadline
    tight = Planner(capacity_per_week=1).plan(case, date(2026, 5, 1))
    assert not tight.fits_deadline
    assert tight.late_tasks


def test_weights_must_sum_to_one():
    with pytest.raises(ValueError):
        Weights(0.5, 0.5, 0.5)


def test_add_working_days_skips_weekends():
    assert add_working_days(date(2026, 1, 9), 2) == date(2026, 1, 12)  # Fri + 1 -> Mon
    assert add_working_days(date(2026, 1, 10), 1) == date(2026, 1, 12)  # Sat -> Mon


def test_renderers(case):
    plan = Planner().plan(case, START)
    md = to_markdown(plan)
    assert md.startswith("# Transition plan: EX-100:2018 → EX-100:2024")
    assert "| Priority | Task |" in md
    g = to_gantt(plan)
    assert g.startswith("gantt") and "milestone" in g
    assert to_csv(plan).splitlines()[0].startswith("id,title,requirement")
    assert '"fits_deadline"' in to_json(plan)


def test_unknown_requirement_reference():
    with pytest.raises(CaseLoadError, match="unknown requirement"):
        parse_case(
            {
                "name": "x",
                "from": "A",
                "to": "B",
                "deltas": [{"ref": "1"}],
                "items": [{"id": "i", "requirements": ["2"]}],
            }
        )


def test_bad_enum():
    with pytest.raises(CaseLoadError, match="not one of"):
        parse_case({"name": "x", "from": "A", "to": "B", "deltas": [{"ref": "1", "impact": "huge"}]})


def test_cli_plan(capsys):
    rc = main(["plan", str(EX), "--start", "2026-01-05", "--capacity", "5"])
    assert rc == 0
    assert "Transition plan" in capsys.readouterr().out


def test_cli_overrun_exit_code(capsys):
    assert main(["plan", str(EX), "--start", "2026-06-01", "--capacity", "1"]) == 3


def test_cli_bad_weights(capsys):
    assert main(["plan", str(EX), "--weights", "1,1,1"]) == 2

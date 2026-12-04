# Effort model

Effort for one task (one requirement delta × one exposed item) is:

```
effort_days = base[category] × kind_factor[item.kind] × impact_factor[delta.impact]
```

rounded to the nearest quarter day, with a minimum of 0.25 days.

## Defaults

| Change category | Base (days) |
|---|---:|
| added | 3.0 |
| modified | 2.0 |
| removed | 0.5 |
| clarified | 0.25 |

| Item kind | Factor |
|---|---:|
| asset | 1.5 |
| supplier | 1.25 |
| system | 1.25 |
| contract | 1.0 |
| procedure | 0.75 |
| training | 0.5 |

| Impact | Factor |
|---|---:|
| low | 0.5 |
| medium | 1.0 |
| high | 1.75 |
| critical | 2.5 |

## Calibrating

The defaults are a neutral starting point. After each transition, compare the
estimated effort with actuals and override the tables:

```python
from transition_planner import EffortModel, ChangeCategory, ItemKind
model = EffortModel(
    base={ChangeCategory.ADDED: 4.0},
    kind={ItemKind.ASSET: 2.0},
)
```

Keep calibration data in version control next to your case files so that the
basis of every estimate stays auditable.

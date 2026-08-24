"""Quality and activation thresholds — single source of truth.

Analysis (psychoeducational, not clinical norms):
- schema_moderate 4.0: Likert midpoint+; flags possible activation without
  over-calling every 3.5 as "high".
- schema_high 4.7: ~1 SD above midpoint on a 1–6 scale in typical YSQ literature
  (Young et al. often use 4+; we split moderate/high to reduce false alarms).
- completion_ok 0.70: below this, means are unstable (too many skips).
- completion_high 0.90: enough items for reverse-consistency checks.
- reverse_flag_delta 2.0: inverted reverse item disagrees with the rest.
- reverse_flag_limit 3: several schemas inconsistent → possible inattention.
- variance_acquiescence 0.15: almost no within-schema spread + many answers
  suggests yea-saying / straight-lining.
"""

from .catalog import thresholds as _t


def get() -> dict:
    return _t()

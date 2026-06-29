"""StarShield decision rules — thin re-export shim.

The rule-evaluation primitives are defined (and unit-tested) inside
``database_build/build_kb.py`` so the validator and the engine evaluate the
SAME logic against the SAME data. The engine imports them through this module
rather than reaching into the build script directly, so:

  * build_kb.py is never modified (zero churn, zero risk to strict/tests), and
  * if the primitives are ever physically moved here, only this file changes.

Importing build_kb has no side effects: its ``main()`` is guarded by
``if __name__ == "__main__"`` and module-level code is just path constants.
"""
from database_build.build_kb import (  # noqa: F401  (re-export)
    eval_rule,
    evaluate_group,
    gate_decision,
    evaluate_eligibility,
    tier_of,
    handling_effect,
    rank_pair,
    config_dimension,
)

__all__ = [
    "eval_rule",
    "evaluate_group",
    "gate_decision",
    "evaluate_eligibility",
    "tier_of",
    "handling_effect",
    "rank_pair",
    "config_dimension",
]

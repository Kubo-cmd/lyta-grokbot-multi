#!/usr/bin/env python3
"""Causal feature guard for the LYTA eval dataset.

Lopez de Prado's "one extra input" lesson: a feature that improves the test
score can be the one that loses live, if it is a collider or a descendant
of the target.  A budget verdict such as ``verdict`` is computed after
realized P&L, so it is a common effect of the trade outcome and of other
outcomes.  Feeding it back into the model makes the model score the gate
instead of the market.

This module makes that failure mode loud:

    validate_feature_set(features)  ->  CausalGuardError if a forbidden
    (outcome/feedback) field is present.

It does not try to discover causality statistically (that needs a
time-series design and is out of scope for this tool).  It enforces the
policy that this repo can enforce: only pre-trade fields may be features.

Usage
-----
>>> from causal_guard import validate_feature_set
>>> validate_feature_set({"pair": "X/SOL", "combined_score": 0.4})
>>> validate_feature_set({"pnl_pct": 0.5})
causal_guard.CausalGuardError: ...
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Set, Tuple

__all__ = ["CausalGuardError", "FORBIDDEN_FEATURES", "validate_feature_set"]


class CausalGuardError(ValueError):
    """Raised when a feature looks like the target or a budget-verdict field."""


#: Feature names that must never appear in a feature vector.
#
# The value is the causal reason.  Keep the list short and exact; generic
# words like ``size`` would produce false positives on legitimate pre-trade
# fields.
FORBIDDEN_FEATURES: Dict[str, str] = {
    "pnl_pct": "realized P&L is the target",
    "pnl": "realized P&L is the target",
    "pnl_sol": "realized P&L is the target",
    "pnl_usd": "realized P&L is the target",
    "return": "realized return is the target",
    "returns": "realized return is the target",
    "verdict": "budget verdict is computed after realized P&L (collider)",
    "budget_verdict": "budget verdict is computed after realized P&L (collider)",
    "stand_down": "stand-down is a budget verdict",
    "stand_down_count": "stand-down count is a budget-verdict aggregate",
    "pnl_ok": "realized outcome flag",
    "success": "realized outcome flag",
    "closed_trade": "realized close flag",
    "win": "realized outcome flag",
    "pnl_curve": "realized P&L curve (post-trade)",
    "paper_size": "feedback/state from past verdicts; a window max is post-hoc",
    "position_size": "feedback/state from past verdicts",
    "size": "feedback/state; use only a strictly pre-window size if at all",
}


def _bad_features(
    features: Mapping[str, Any], target: Optional[Mapping[str, Any]] = None
) -> Tuple[Set[str], Set[str]]:
    bad = {name for name in features if name in FORBIDDEN_FEATURES}
    overlap: Set[str] = set()
    if target is not None:
        overlap = set(features) & set(target)
    return bad, overlap


def validate_feature_set(
    features: Mapping[str, Any],
    target: Optional[Mapping[str, Any]] = None,
) -> None:
    """Raise :class:`CausalGuardError` if ``features`` leaks outcomes.

    Parameters
    ----------
    features:
        The feature mapping that would be fed to a model/gate.
    target:
        Optional target mapping.  Any key shared with ``features`` is a
        direct leakage path and is rejected.

    Raises
    ------
    CausalGuardError
        If a forbidden feature is present, or the feature/target sets overlap.
    """
    if not isinstance(features, Mapping):
        raise TypeError("features must be a mapping of name -> value")

    bad, overlap = _bad_features(features, target)
    if bad or overlap:
        parts: list[str] = []
        if bad:
            parts.append(
                "forbidden feature(s): "
                + "; ".join(
                    f"{name} ({FORBIDDEN_FEATURES[name]})" for name in sorted(bad)
                )
            )
        if overlap:
            parts.append(
                "feature/target overlap: " + ", ".join(sorted(overlap))
            )
        raise CausalGuardError(
            "CausalGuard: "
            + " | ".join(parts)
            + ". These fields are realized-outcome or budget-verdict data; "
            "a model using them can score well in test and lose live, or "
            "simply memorize the answer."
        )


if __name__ == "__main__":  # small CLI smoke test
    import sys

    try:
        validate_feature_set({"pair": "X/SOL", "combined_score": 0.4})
        print("ok: no outcome/feedback fields")
        sys.exit(0)
    except CausalGuardError as exc:
        print(f"FAIL: {exc}")
        sys.exit(1)
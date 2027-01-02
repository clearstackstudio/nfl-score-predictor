"""Top-confidence tier: straight-up winner identification at >=90%.

Membership construction (identical to the Dec 15, 2026 all-sport
diagnosis and calibration rebuild, which certified this tier
out-of-sample): the model's straight-up win probability for the home
team is Phi(our_spread / MARGIN_RMSE), with MARGIN_RMSE = 13.76, the
model's published season margin RMSE. A game is in the tier when the
FAVORED team's win probability is >= 0.90. Certified walk-forward
out-of-sample: the >=0.90 tier realized 98.2% (56-1) -- see
calibration-rebuild-read-2026-12-15.md. These are mismatch games where
the market names the same winner almost every time; the tier is winner
identification, NOT a spread pick and not a betting edge.

Membership is computed once, at board-generation time, from the
published board's our_spread, and frozen onto the pick as
``top_confidence``. It is NEVER recomputed retroactively: grading and
display read the frozen flag, so a pick's tier status can never change
after publication.
"""
from __future__ import annotations

import math

# The model's published season margin RMSE -- the sigma of the SU win
# probability the Dec 15 diagnosis/calibration study scored.
MARGIN_RMSE = 13.76

TIER_THRESHOLD = 0.90


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def win_prob(our_spread: float) -> float:
    """P(home team wins straight up) = Phi(our_spread / MARGIN_RMSE).

    our_spread is the model's predicted home margin (positive = home
    favored), exactly as published on the board (rounded to 0.1), so
    the stored value is reproducible from the board alone.
    """
    return normal_cdf(our_spread / MARGIN_RMSE)


def fav_win_prob(our_spread: float) -> float:
    """Win probability of the model's straight-up favorite."""
    return normal_cdf(abs(our_spread) / MARGIN_RMSE)


def tier_fields(our_spread: float) -> dict:
    """The additive pick fields frozen at generation time."""
    wp = win_prob(our_spread)
    return {
        "win_prob": round(wp, 3),
        "top_confidence": fav_win_prob(our_spread) >= TIER_THRESHOLD,
    }


def su_fields(our_spread: float) -> dict:
    """Straight-up pick fields (added 2027-01-01, Bryant-requested): the
    model favorite in every game, surfaced from the same win_prob the
    tier is built on -- su_pick is the favored side and su_prob its win
    probability (always >= 0.5). Frozen at generation like the tier
    fields; grading records the result under "su" for every game."""
    return {
        "su_pick": "home" if our_spread >= 0 else "away",
        "su_prob": round(fav_win_prob(our_spread), 3),
    }


def tier_result(pick: dict, home_score: float, away_score: float) -> str:
    """Grade a frozen tier pick: did the model's favorite win SU?"""
    actual_margin = home_score - away_score
    return "win" if (pick["our_spread"] > 0) == (actual_margin > 0) else "loss"

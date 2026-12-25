"""Paper feeds must not fabricate analysis metrics.

MemecoinsFeed used to RNG-draw analyst_score (0.20-0.98) and dev_pct (2-45)
independently of the candidate's inputs. Now analyst_score is a deterministic
function of the inputs via the SAME desk scorer the live lane and lane.py use,
dev_pct is MISSING (None) because the synthetic feed has no creator-balance
source, and progress is MISSING (None) because the synthetic feed has no
on-chain progress source. These tests lock that in so a future refactor can't
reintroduce RNG or fabricate progress.
"""
import random

import pytest

from papercore.feeds import MemecoinFeed
from pumpfun_desk_simulator import _desk_analyst_score


def _advance(seed: int = 0, steps: int = 3):
    feed = MemecoinFeed()
    rng = random.Random(seed)
    snap = None
    for _ in range(steps):
        snap = feed.advance(rng)
    return snap


def _expected(snap):
    # Same sources lane.py uses: snap.liquidity_usd / snap.volume_24h attrs,
    # snap.features["buys_5m"/"top10_pct"/"rug_risk"].
    return _desk_analyst_score(
        snap.liquidity_usd,
        snap.features["buys_5m"],
        snap.volume_24h,
        snap.features["top10_pct"],
        snap.features["rug_risk"],
    )


def test_analyst_score_equals_desk_scorer_not_rng():
    snap = _advance()
    # abs=1e-12: an RNG draw would NOT equal the scorer, so this fails loudly
    # if analyst_score is ever fabricated again.
    assert snap.features["analyst_score"] == pytest.approx(_expected(snap), abs=1e-12)
    assert 0.0 <= snap.features["analyst_score"] <= 1.0


def test_dev_pct_is_missing_not_fabricated():
    assert _advance().features["dev_pct"] is None


def test_progress_is_missing_not_fabricated():
    # The synthetic feed has no on-chain progress source either: the lane must
    # abstain on the progress gate (not fabricate a 10-72 value) and trade on
    # its available signals. Guards the honest MISSING contract for progress.
    assert _advance().features["progress"] is None


def test_same_seed_reproduces_analyst_and_missing_dev():
    a = _advance(seed=7, steps=5).features
    b = _advance(seed=7, steps=5).features
    assert a["analyst_score"] == pytest.approx(b["analyst_score"], abs=1e-12)
    assert a["dev_pct"] is None and b["dev_pct"] is None


def test_analyst_tracks_inputs_not_a_constant():
    strong = _desk_analyst_score(1_000_000, 900, 500_000, 10, 0.5)
    weak = _desk_analyst_score(2_000, 3, 1_500, 95, 9.5)
    assert strong > weak
    # The live feed's analyst tracks the same scorer (not a constant).
    snap = _advance(seed=3, steps=4)
    assert snap.features["analyst_score"] == pytest.approx(_expected(snap), abs=1e-12)
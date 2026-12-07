"""Canonical A3b gate knobs for the pump.fun paper desk.

Every live/consensus path imports from here instead of redefining the numbers
locally.  Changing a value in one place is the only way to change the gate.

A3b (agreed with the desk):  |combined score| >= SIGNAL_GATE AND
matching BUY votes >= CONSENSUS_MIN, and the voter roster must contain at
least 8 *distinct* paper sources (no clones) for the consent to mean anything.

Paper-only: no real trades, no capital.
"""

# --- A3b gate (unchanged from the desk consensus) --------------------------
CONSENSUS_MIN = 7          # matching BUY votes required (out of 8)
SIGNAL_GATE = 0.35         # |combined score| required

# --- Paper capital / sizing (zero-burn) ------------------------------------
PAPER_CAPITAL = 6.00       # total paper pool, never real
PAPER_MICRO_MIN = 0.20     # smallest base per position
PAPER_MICRO_MAX = 0.85     # largest base per position
PAPER_RISK_PCT = 0.03      # one trade = 3% of paper capital

# --- Voter independence guard ----------------------------------------------
DISTINCT_VOTERS_REQUIRED = 8  # clones do not count as independent consent
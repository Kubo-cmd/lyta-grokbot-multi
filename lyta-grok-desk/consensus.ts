// Shared 12-bot consensus tally for the LYTA paper desk.
//
// The desk needs a qualified MAJORITY ON ONE SIDE, not just 7 active bots.
// A 4-long / 3-short split is 7 active votes but is not a long consensus.
// This module is pure so it can be unit-tested without the Paper runtime.

export type VoteSide = "long" | "short" | "pass";

export interface Vote {
  side: VoteSide;
  conviction: number;
  positionMult: number;
}

export interface Tally {
  long: number;
  short: number;
  pass: number;
  total: number;
  side: "long" | "short" | "pass";
  sideVotes: number;
  conviction: number;
  qualified: boolean;
}

/**
 * Tally bot votes and return the winning side when one side has at least
 * `consensusBar` votes and is strictly ahead of the other side.
 *
 * Conviction is the side-weighted mean of `conviction * positionMult` for the
 * chosen side only, clamped to [0, 1]. Opposing votes do not dilute it.
 */
export function tallyVotes(votes: readonly Vote[], consensusBar: number): Tally {
  if (!Number.isFinite(consensusBar) || consensusBar < 0) {
    throw new Error("consensusBar must be a non-negative number");
  }

  let long = 0;
  let short = 0;
  let total = 0;
  let longConviction = 0;
  let shortConviction = 0;

  for (const vote of votes) {
    total += 1;
    if (vote.side === "pass") continue;

    const weight = Math.max(0, vote.conviction) * Math.max(0, vote.positionMult);
    if (vote.side === "long") {
      long += 1;
      longConviction += weight;
    } else {
      short += 1;
      shortConviction += weight;
    }
  }

  const hasLong = long > short && long >= consensusBar;
  const hasShort = short > long && short >= consensusBar;
  const side = hasLong ? "long" : hasShort ? "short" : "pass";
  const sideVotes = side === "long" ? long : side === "short" ? short : 0;
  const sideConviction = side === "long" ? longConviction : side === "short" ? shortConviction : 0;

  return {
    long,
    short,
    pass: total - long - short,
    total,
    side,
    sideVotes,
    conviction: sideVotes === 0 ? 0 : Math.min(sideConviction / sideVotes, 1.0),
    qualified: side !== "pass" && sideVotes >= consensusBar,
  };
}
// Regression tests for the 12-bot consensus gate.
//
// These are pure, paper-only logic tests. No trading, no network, no wallet.

import { describe, expect, test } from "bun:test";
import { tallyVotes, type Vote } from "./consensus";

function votesFor(
  long: number,
  short: number,
  conviction = 0.6,
  positionMult = 1,
): Vote[] {
  const votes: Vote[] = [];
  for (let i = 0; i < long; i++) {
    votes.push({ side: "long", conviction, positionMult });
  }
  for (let i = 0; i < short; i++) {
    votes.push({ side: "short", conviction, positionMult });
  }
  for (let i = 0; i < 12 - long - short; i++) {
    votes.push({ side: "pass", conviction, positionMult });
  }
  return votes;
}

describe("tallyVotes", () => {
  test("requires a 7/12 majority on one side, not 7 active votes", () => {
    // Regression: the old gate counted 4 long + 3 short = 7 active and traded.
    const tally = tallyVotes(votesFor(4, 3), 7);
    expect(tally.qualified).toBe(false);
    expect(tally.side).toBe("pass");
    expect(tally.sideVotes).toBe(0);
    expect(tally.long).toBe(4);
    expect(tally.short).toBe(3);
    expect(tally.pass).toBe(5);
  });

  test("accepts exactly 7/12 on one side", () => {
    const tally = tallyVotes(votesFor(7, 4), 7);
    expect(tally.qualified).toBe(true);
    expect(tally.side).toBe("long");
    expect(tally.sideVotes).toBe(7);
  });

  test("rejects a 6/6 tie even when 12 bots are active", () => {
    const tally = tallyVotes(votesFor(6, 6), 7);
    expect(tally.qualified).toBe(false);
    expect(tally.side).toBe("pass");
    expect(tally.sideVotes).toBe(0);
  });

  test("weights conviction only from the chosen side", () => {
    const votes: Vote[] = [
      ...Array.from({ length: 7 }, () => ({
        side: "long" as const,
        conviction: 1,
        positionMult: 1,
      })),
      ...Array.from({ length: 5 }, () => ({
        side: "short" as const,
        conviction: 0.2,
        positionMult: 0.2,
      })),
    ];
    const tally = tallyVotes(votes, 7);
    expect(tally.qualified).toBe(true);
    expect(tally.conviction).toBeCloseTo(1.0);
    expect(tally.long).toBe(7);
    expect(tally.short).toBe(5);
  });

  test("returns zero conviction when nothing qualifies", () => {
    const tally = tallyVotes(votesFor(0, 0), 7);
    expect(tally.qualified).toBe(false);
    expect(tally.side).toBe("pass");
    expect(tally.sideVotes).toBe(0);
    expect(tally.conviction).toBe(0);
    expect(tally.total).toBe(12);
  });
});
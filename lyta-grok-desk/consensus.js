// consensus.ts
function tallyVotes(votes, consensusBar) {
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
    if (vote.side === "pass")
      continue;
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
    conviction: sideVotes === 0 ? 0 : Math.min(sideConviction / sideVotes, 1),
    qualified: side !== "pass" && sideVotes >= consensusBar
  };
}
export {
  tallyVotes
};

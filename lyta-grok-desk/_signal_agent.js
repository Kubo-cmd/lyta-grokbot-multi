// Paper SDK ambient declarations (resolved by Paper runtime at load time)
/// <reference path="paper.d.ts" />
// === LYTA Trading Desk Signal Agent ===
// Scans for incoming opportunities: new market signals, trending tokens,
// unusual momentum, and feeds signals to the desk.
// Pure research — never calls positions.open.
export const run = async (agent) => {
    await agent.log(`=== 📡 LYTA GROKBOT SIGNAL — scanning for opportunities ===`);
    const signals = [];
    let scanIncomplete = false;
    // 1. New market signals (paper-only first)
    try {
        // placeholder — paper-only signals from paper terminal
        if (launches && Array.isArray(launches) && launches.length > 0) {
            for (const l of launches.slice(0, 5)) {
                const age = l.ageSeconds ?? l.age ?? 120;
                const vol = l.volume ?? 0;
                const holders = l.holders ?? 0;
                const isNew = age < 300;
                const rising = vol > 1000;
                if (isNew && rising && holders > 40) {
                    signals.push({
                        type: "signal:alternate",
                        name: `${l.name ?? "MEME"}-${l.symbol ?? ""}`.slice(0, 20),
                        confidence: 0.85, detail: `age=${age}s vol=${vol} holders=${holders}`,
                    });
                }
            }
        }
    }
    catch (_) {
        scanIncomplete = true;
        await agent.log("[SIGNAL] INCOMPLETE: launch scan failed.");
    }
    // 2. Trending / momentum scanner (Paper Papertrade)
    try {
        const markets = await agent.papertrade?.markets?.list?.();
        if (markets && Array.isArray(markets)) {
            for (const m of markets) {
                const chg = Math.abs(m.change24h ?? 0);
                if (chg > 8 && m.volume > 100000) {
                    signals.push({
                        type: "papertrade:momentum",
                        name: m.asset ?? "BTC",
                        confidence: 0.72, detail: `24h=${m.change24h.toFixed(1)}% vol=${m.volume.toFixed(0)}`,
                    });
                }
            }
        }
    }
    catch (_) {
        scanIncomplete = true;
        await agent.log("[SIGNAL] INCOMPLETE: market signal scan failed.");
    }
    // 3. Social lookup (trending on GMGN/dexscreener)
    try {
        const trending = await agent.social?.getTrending?.();
        if (trending?.length) {
            for (const t of trending.slice(0, 5)) {
                signals.push({
                    type: "social:trending",
                    name: t.id ?? t.name ?? "MEME",
                    confidence: 0.65, detail: "viral activity",
                });
            }
        }
    }
    catch (_) {
        scanIncomplete = true;
        await agent.log("[SIGNAL] INCOMPLETE: social scan failed.");
    }
    if (signals.length === 0) {
        if (scanIncomplete) {
            await agent.log("[SIGNAL] INCOMPLETE: scan did not finish; no opportunity result.");
        }
        else {
            await agent.log(`[SIGNAL] No actionable opportunities found in this window.`);
        }
        return;
    }
    await agent.log(`[SIGNALS FOUND] ${signals.length} live signal(s) — distributing to desk agents.`);
    for (const s of signals) {
        await agent.log(`  ⚡ ${s.type} → ${s.name} | confidence ${s.confidence.toFixed(2)} | ${s.detail}`);
        // Route to desk: notify paper agent via shared state / notification channel
        try {
            const notif = await agent.notifications?.post?.({
                topic: "desk:opportunity",
                payload: { type: s.type, name: s.name, confidence: s.confidence, source: "signal" },
            });
            await agent.log(`      → routed to desk (notification id: ${notif?.id ?? "pending"})`);
        }
        catch (_) {
            await agent.log("[SIGNAL] INCOMPLETE: failed to route opportunity notification.");
        }
    }
};

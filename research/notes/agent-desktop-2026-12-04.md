# agent-desktop (Vercel Labs) — external tool note (2026-12-04)

Source: [@0xzouzou](https://x.com/0xzouzou), status `2128873209369907547`, 2026-12-04.

> 想让 AI 帮你操作电脑上的软件，靠截图认按钮，点错是常事。 agent-desktop（2.8 万星）是 Vercel Labs 出的工具，换了个做法：它不读像素，直接读系统的无障碍树，把每个能点的元素编上号，agent 点编号、再读一遍界面确认结果。 它在后台跑，你照常用电脑；几个 agent 还能同时开工，各用各的光标，不抢你的屏幕。 Mac、Windows、Linux 都支持，给 Claude Code、Codex 这类编程 agent 装上就能用。

English gloss: instead of screenshot-based button clicking, agent-desktop reads the OS accessibility tree, numbers every actionable element, has the agent click a number, and re-reads the UI to confirm the result. It runs in the background; several agents can work at once, each with its own cursor, without stealing your screen. It supports macOS, Windows, and Linux and drops into Claude Code, Codex, and similar coding agents.

Tool: https://github.com/vercel-labs/agent-desktop, tag `v1.0.1`. At inspection, ~28.1k stars / ~2.1k forks. This note is a standalone observation; it does **not** change the frozen x20 target (20 matrix rows / 10 sources) or its validation results, and it does **not** change the 7/12 vote gate or the 0.05 SOL paper-only rule.

## What the post claims

- Screenshot-based clicking is unreliable; agent-desktop reads the OS accessibility tree instead.
- The tool returns a ref for every actionable element; the agent acts on a ref and re-snapshots to verify.
- It runs in the background so the user can keep working; multiple agents can run at once with separate cursors and without stealing the screen.
- It supports macOS, Windows, and Linux and is installable for Claude Code / Codex-class agents.

## What the repo actually does (tag `v1.0.1`)

- Rust CLI and C library, installable via npm; native x64/ARM64 binaries. The README: "A CLI and C library for macOS, Windows and Linux. A snapshot returns JSON with a ref for every element an agent can act on. The agent acts on a ref and snapshots again to check, with no pixel matching; the loop stays in your agent."
- Snapshot/action/ref lifecycle: a snapshot allocates refs; `click`/`type`/`drag` act on refs; a second snapshot verifies the effect. Refs are scoped to the selected session namespace, so a ref is not a cross-session handle.
- Progressive skeleton traversal for dense apps (Slack, VS Code, Notion); CDP launch for Chromium-based apps; drill-down from an existing ref; partial observations report completeness and skipped depth rather than silently truncating.
- No model inside: the loop stays in the agent. The optional JEV helper sends screen descriptions to a configured model provider and is separate from the native CLI.
- Privacy: snapshots, clipboard reads, screenshots, command output, and debug artifacts can contain private desktop content. Keep them out of public logs and uploads.
- The post's multi-agent / separate-cursor claim is plausible for a ref-based CLI, but the README I inspected does not benchmark it. Treat that specific claim as unverified.

## LYTA verdict

**Observe; adapt only for internal agent tooling. No paper-desk change.**

This is not a trading or market-data product: no order path, no execution, no audited P&L, and no evidence of a trading edge. 18 likes / 864 views / 4 replies (one visible reply) at inspection — signal about a tool, not about the market.

The transferable pattern is already implemented by Hermes' `computer-use` (cua-driver): accessibility-tree snapshot → stable element refs → act by ref → fresh re-snapshot to verify → escalate only on a returned signal. The useful lesson is confirmation discipline, not novelty: use structured, addressable state instead of pixels, and keep the decision loop outside the tool. For LYTA that means keep the desk's structured market data and explicit 7/12 gate; do not add a desktop agent to the paper path.

If a desktop-agent interface is later in scope, the safe shape is:

1. Snapshot into a session namespace; never reuse refs across sessions.
2. Act by ref only; re-snapshot after every state-changing action.
3. Read the effect/verified result and escalate only on a signal; no blind retries.
4. Keep private desktop content out of logs, uploads, and the research corpus.
5. Do not add an optional model-in-the-loop helper to the trading path.

Next step: none for the paper desk. No repo change beyond this note, the notes index, the `LEARNINGS.md` / `GET_STARTED.md` pointers, and the onboarding test assertion.
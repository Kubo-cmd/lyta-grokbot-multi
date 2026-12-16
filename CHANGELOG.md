# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Issue #11 confirmed-tx ledger (`lyta_realized_ledger.py`): realized P&L from
  balance deltas only, hash-chained append-only entries, three-level recon,
  paper marks labeled and unmixable. Lamport fixture tests (partial sell, ATA
  rent, failed tx, duplicate sig, out-of-order confirmation).
- Issue #10 proof gates (`lyta_proof_replay.py`, `lyta_go_live_gate.py`):
  deterministic replay through consensus → safety → budget → kill, five golden
  logs, phase failure-path catalog, CI replay/golden/coverage job, explicit
  go-live conjunction. Existing tests/guard/secret-scan CI is kept.
- Standalone fixture / specified-not-wired go-live gates (not imported by
  paper or live runners; live evidence bits stay False):
  `#4` mint/pool fail-closed (`lyta_mint_safety.py`),
  `#5` durable kill switch (`lyta_kill_switch.py`),
  `#7` verified-equity loss caps (`lyta_loss_budget.py`),
  `#8` 12 unique identities / 7 on the same side (`lyta_identity_consensus.py`),
  `#9` sourced evidence or abstain (`lyta_evidence_contract.py`).
- Frogify / Stanford GrokBot claim-check research note
  (`research/notes/2026-12-13-0xfrogify-stanford-grokbot.md`) with discoverability
  tests.
- RGK Degen / Grok Bot claim-check research note
  (`research/notes/2026-12-06-rgk-degen-grokbot-gain.md`) with discoverability
  tests and an honest-results page (`RESULTS.md`).
- GitHub Actions CI (`.github/workflows/ci.yml`): full test suite, paper-only
  guard, x20 research validation, and a high-confidence secret scan.
- Community entry points: Code of Conduct, issue templates, PR template,
  Dependabot, and `requirements-dev.txt` test setup.
- Pytest config so bare `pytest` collects the full suite (same count as
  `make tests`).

### Notes
- No tagged release yet. The first release will be a `paper` release once the
  maintainer approves publishing; per `GOVERNANCE.md`, nothing is committed or
  pushed without explicit approval.
- Paper-only / observation-only throughout: no live trading behavior changed.

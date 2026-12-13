# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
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

## Summary

<!-- What changed and why, in 2-4 sentences. Paper-only: name any desk/spec files touched. -->

## Verification (paste real output)

- [ ] `make tests` — <!-- N passed -->
- [ ] `make guard` (if guard/desk logic touched)
- [ ] `make research-x20` (if research lane touched)
- [ ] Demo command run, if applicable: <!-- command + exit/result -->

## Guardrails checklist

- [ ] Paper-only behavior intact — no real trades, signing, wallet import, live capital, or scheduled capital-moving jobs
- [ ] No secrets, tokens, keys, wallet data, or private logs included (use `[REDACTED]`)
- [ ] No generated `*.log` / `*.csv` / `*.jsonl` run artifacts staged
- [ ] Docs updated in the same change; if the test count changed, every stated count (`README.md`, `GOVERNANCE.md`, `docs/`) was updated to match
- [ ] Frozen spec constants unchanged, or the change explicitly says why and what approval covers it

## Notes for reviewers

<!-- Risks, trade-offs, follow-ups, screenshots/recordings for UI changes. -->

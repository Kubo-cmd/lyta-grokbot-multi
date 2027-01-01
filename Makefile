# Zero-burn desk health targets. All modes are paper-only / read-only by default.
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
.PHONY: run-nice check check-repo lint tests tests-smoke simulator guard research-x20 research-x20-report proof-gates desk-build

run-nice: lint check tests-smoke guard research-x20 simulator
	@echo "═══ LYTA desk health: ALL STEPS OK ═══"

check:
	@command -v paper >/dev/null 2>&1 || { \
		echo "check: 'paper' CLI (Circuit paper harness) not found on PATH."; \
		echo "       It is an external tool, not a repo dependency."; \
		echo "       Repo-only checks: 'make check-repo'"; \
		exit 127; }
	cd lyta-grok-desk && bun run check

check-repo:
	@$(PYTHON) -m ruff check .
	cd lyta-grok-desk && bunx tsc --noEmit
	cd lyta-grok-desk && bun test consensus.test.ts venue_standdown.test.ts vote_rules.test.ts
	$(PYTHON) -m pytest tests/test_guard.py tests/test_guard_wiring.py -q

desk-build:
	cd lyta-grok-desk && bunx tsc

lint:
	@$(PYTHON) -m ruff check .

tests:
	$(PYTHON) -m pytest tests/ test_paper_desk_simulator.py -q

tests-smoke:
	$(PYTHON) -m pytest test_paper_desk_simulator.py -q

simulator:
	$(PYTHON) pumpfun_desk_simulator.py --quiet

guard:
	$(PYTHON) -m pytest tests/test_guard.py tests/test_guard_wiring.py -q
	@$(PYTHON) guard/hook.py --tool shell --args-json '{"command":"import solana"}' >/dev/null; \
		code=$$?; test "$$code" -eq 2 || { echo "guard FAILED: expected block, got $$code"; exit 1; }
	@$(PYTHON) guard/hook.py --tool file_write --args-json '{"path":"trading_desk.html","content":"x"}' >/dev/null; \
		code=$$?; test "$$code" -eq 0 || { echo "guard FAILED: expected allow, got $$code"; exit 1; }
	@tmp=$$(mktemp -d); \
		printf '{"policy_version":1,"rules":[{"id":"block_all","tools":["subprocess"],"pattern":".*"}]}' > $$tmp/policy.json; \
		if LYTA_GUARD_POLICY=$$tmp/policy.json timeout 20 $(PYTHON) web_dashboard.py --no-open --port 8098 > $$tmp/dash.log 2>&1; then \
			echo "guard FAILED: dashboard launched with a blocking policy"; cat $$tmp/dash.log; exit 1; \
		fi; \
		grep -q "Blocked by the paper-only guard" $$tmp/dash.log || { \
			echo "guard FAILED: dashboard did not report a guard block"; cat $$tmp/dash.log; exit 1; }; \
		rm -rf $$tmp; \
		echo "e2e: dashboard blocked by guard (exit 1)"

research-x20:
	$(PYTHON) research/x20/validator.py --matrix research/x20/matrix.csv --sources research/x20/sources.json

research-x20-report:
	$(PYTHON) research/x20/build_report.py --matrix research/x20/matrix.csv --sources research/x20/sources.json --out research/x20/REPORT.md

proof-gates:
	$(PYTHON) -m pytest tests/test_realized_pnl_ledger.py tests/test_proof_gates.py tests/test_identity_consensus.py tests/test_evidence_contract.py tests/test_mint_safety.py tests/test_kill_switch.py tests/test_loss_budget.py tests/test_standalone_gates_not_wired.py -q
	$(PYTHON) -m lyta_proof_replay --check-golden tests/fixtures/proof_gates
	$(PYTHON) tools/safety_coverage.py

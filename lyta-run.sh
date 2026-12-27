#!/usr/bin/env bash
# lyta-run.sh — zero-burn health check for the LYTA Trading Desk repo.
# Runs the real chain (no mocks, no stubs) and reports actual output+timing.
# Safe to re-run: fully deterministic paper path, idempotent.
set -u

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO" || exit 1

# Resolve a Python 3.12+ interpreter: the desk code uses datetime.UTC and
# PEP 604 unions, which the default python3 (3.9) cannot parse/import.
# Override with PYTHON=/path/to/python3.12 etc.
# Prefer the repo's .venv when present (it pins the desk's deps, e.g. pytest);
# otherwise fall back to a system 3.12+/3.13 interpreter.
PY="${PYTHON:-}"
if [ -z "$PY" ] && [ -x "$REPO/.venv/bin/python" ]; then
  PY="$REPO/.venv/bin/python"
fi
if [ -z "$PY" ]; then
  for cand in python3.12 python3.13; do
    if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
  done
fi
if [ -z "$PY" ]; then
  echo "ERROR: need Python 3.12+ (have: $(python3 --version 2>&1)). Install 3.12+ or set PYTHON=." >&2
  exit 1
fi
echo "── python: $PY ($("$PY" --version 2>&1))"

pass=0; fail=0
note() { echo; echo "═══ $* ═══"; }

step() { # step <name> <command...>
  local name="$1"; shift
  local t0 t1 rc
  t0=$(date +%s%N)
  echo "── step: $name"
  "$@"
  rc=$?
  t1=$(date +%s%N)
  echo "   [exit=$rc  real=$(( (t1-t0)/1000000 ))ms]"
  if [ $rc -eq 0 ]; then pass=$((pass+1)); else fail=$((fail+1)); fi
  return $rc
}

note "LYTA desk zero-burn health check (Rei Kubota's paper-only desk)"
echo "This run is observation only. No trades executed."
step "1. Paper desk schema/check (cd lyta-grok-desk, bun run check)" \
  bash -c 'cd lyta-grok-desk && bun run check'
step "2. x20 research matrix validation (read-only)" \
  "$PY"  research/x20/validator.py --matrix research/x20/matrix.csv --sources research/x20/sources.json
step "3. Unit tests (pytest, repo root)" \
  "$PY"  -m pytest test_paper_desk_simulator.py -q
step "4. Paper-only simulator default run (no network, no API keys)" \
  "$PY"  pumpfun_desk_simulator.py --quiet
step "5. Simulator --help is instant (sanity: CLI parses)" \
  "$PY"  pumpfun_desk_simulator.py --help >/dev/null

echo
echo "═══ RESULT: $pass ok / $fail failed ═══"
[ $fail -eq 0 ]

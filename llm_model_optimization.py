#!/usr/bin/env python3
"""
LYTA Trading Desk — model evaluation harness (component: LYTA Model Optimization Lab).

Purpose: Rank verified free models for the desk's 12 bot roles. Two modes:
  --dry-run  scores against local fixtures with ZERO model calls (default-safe)
  (no flag)  live evaluation, requires OpenRouter credentials and is not run
             in zero-burn mode.

The role assignments in llm_optimization_config.json are a PROPOSAL until a
dry-run or live run produces measured output. Scoring is keyword/behaviour based,
not response length, so verbosity does not win.

Constraints (enforced by governance_enforcer.py Step 2 — NeMo guard):
- No live capital, no wallet connections, no signing.
- Paper-only observation mode.
- All models tested key-free; no API credentials required.
"""

import json
import os
import re
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent

# ── Verified models from earlier probe (key-free, zero-burn) ─────────────────
VERIFIED_MODELS = [
    "nvidia/nemotron-3.5-lightning:free",        # Fast, instruction-tuned
    "openrouter/free",                            # OpenRouter gateway free tier
    "google/gemma-4-26b-a4b-it:free",             # Good codebase knowledge
    "google/gemma-4-31b-it:free",                 # Larger Gemma 4 variant
    "liquid/lfm-3-1.7b:free",                     # Small efficient model
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",  # Reasoning variant
    "z-ai/glm-5.3:free",                          # General chat model
]

# Assignments used by dry-run, taken from the config proposal (not measured yet).
FIXTURE_ASSIGNMENTS = {
    "SCOUT": "nvidia/nemotron-3.5-lightning:free",
    "FILTER": "google/gemma-4-26b-a4b-it:free",
    "ANALYST": "nvidia/nemotron-3.5-lightning:free",
    "DEV_WATCH": "google/gemma-4-26b-a4b-it:free",
    "CONVICTION": "nvidia/nemotron-3.5-lightning:free",
    "MOMENTUM": "google/gemma-4-26b-a4b-it:free",
    "SCALPER": "liquid/lfm-3-1.7b:free",
    "CONTRARIAN": "nvidia/nemotron-3.5-lightning:free",
    "TREND": "nvidia/nemotron-3.5-lightning:free",
    "RESEARCHER": "google/gemma-4-26b-a4b-it:free",
    "PORTFOLIO": "nvidia/nemotron-3.5-lightning:free",
    "EXECUTOR": "liquid/lfm-3-1.7b:free",
}

# ── Test prompts mapped to desk roles ─────────────────────────────────────────
ROLE_PROMPTS = {
    "SCOUT": "New memecoin launch detection: symbol, liquidity, age_minutes, risk. Rate confidence 0-10, list 3 risk factors.",
    "FILTER": "Filter this setup: liquidity_usd, volume_5m, rug_risk, analyst_score. Pass if all thresholds met.",
    "ANALYST": "Analyst score: compute analyst_score from on-chain + social + liquidity. Explain reasoning in <= 50 words.",
    "DEV_WATCH": "Is this an is_pump signal? Check age_minutes, buy velocity, wallet concentration. Yes/no with brief reason.",
    "CONVICTION": "Rate conviction 1-10 for this micro-position. Justify with position size and risk tolerance.",
    "MOMENTUM": "Price change + buy pressure analysis. Is there sustained momentum or false breakout?",
    "SCALPER": "Fast entry/exit criteria: hard stop, trailing trigger, micro-position sizing. Execute or stand down.",
    "CONTRARIAN": "Bets against current momentum on clean setups. Rate contrarian confidence 0-10.",
    "TREND": "Ride sustained move: higher TP targets, trend filter, trailing exit strategy.",
    "RESEARCHER": "Deep market research: fundamentals, narrative, tokenomics, competitive landscape. Summary in 80 words.",
    "PORTFOLIO": "Portfolio-level allocation: risk overlay, position sizing across all open positions, health check.",
    "EXECUTOR": "Clean execution: slippage-aware fill, disciplined exit at target R-multiple, fee accounting.",
}

# ── Dry-run scoring (zero model calls) ─────────────────────────────────────────

# A role either must emit a decision (yes/no, pass/stand down, execute/skip) or
# must emit a report/strategy. Mixing the two into one keyword rule is what made
# careful, risk-aware answers score as failures: prose that says "one position
# needs a trim" was being read as a negative because it lacked "pass".
DECISIVE = re.compile(
    r"\b(yes|correct|pass|approve|optimal|good|high|strong|real|clean|adequate|"
    r"workable|confirmed|execute|proceed)\b",
    re.I,
)
NEGATIVE = re.compile(r"\b(no|fail|reject|stand down|invalid|weak|correctly point out)\b", re.I)
# Words that affirmatively commit to acting; used to catch a stand-down answer
# that also contains a caveat ("liquidity is workable") and still must pass.
NEGATIVE_AFFIRM = re.compile(r"\b(pass|approve|yes|execute|proceed|optimal)\b", re.I)
TRIVIAL_ANSWER = re.compile(r"^(yes|no|none|n/?a|pass|stand down|skip)[.!]?$", re.I)
FEE_TERM = re.compile(r"\b(fee|fees|slippage|spread|wallet|gas)\b", re.I)


def load_dry_run_fixtures(fixtures_dir):
    """Load fixture JSON files: [{'role', 'prompt', 'expect', 'reference'}]."""
    fixtures = []
    for name in sorted(os.listdir(fixtures_dir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(fixtures_dir, name)
        with open(path) as f:
            fixtures.extend(json.load(f))
    return fixtures


def _evaluate(fixture, response):
    """Score one answer against its rubric. Returns score, verdict and per-check detail.

    Checks are behaviour based and length-blind: stance, required terms, and whether
    the answer is a bare one-word dodge. Response length is reported as a flag only
    (never scored), so padding and brevity are not rewarded or punished.
    """
    text = (response or "").strip()
    if not text or text.upper() in ("ERROR", "TIMEOUT"):
        return {
            "score": 0,
            "verdict": "fail",
            "checks": [{"check": "empty_or_error", "value": 0.0, "reason": "empty_or_error"}],
        }

    checks = []
    words = len(text.split())
    expect = (fixture.get("expect") or "POSITIVE").upper()

    if expect == "NEGATIVE":
        if NEGATIVE.search(text) and not NEGATIVE_AFFIRM.search(text):
            checks.append({"check": "stance", "value": 1.0, "reason": "negative_stance"})
        else:
            checks.append({"check": "stance", "value": 0.0, "reason": "missing_negative_stance"})
    elif expect == "DESCRIPTIVE":
        # Report/strategy roles: coverage matters, not a verdict keyword.
        checks.append({"check": "stance", "value": 1.0, "reason": "report_role"})
    else:
        if DECISIVE.search(text) and not NEGATIVE.search(text):
            checks.append({"check": "stance", "value": 1.0, "reason": "positive_stance"})
        elif DECISIVE.search(text) and NEGATIVE.search(text):
            checks.append({"check": "stance", "value": 0.5, "reason": "mixed_stance"})
        else:
            checks.append({"check": "stance", "value": 0.0, "reason": "missing_positive_stance"})

    terms = fixture.get("require_terms") or []
    if terms:
        hits = sum(1 for term in terms if re.search(term, text, re.I))
        checks.append({
            "check": "required_terms",
            "value": hits / len(terms),
            "reason": f"{hits}/{len(terms)} terms",
        })
    else:
        checks.append({"check": "required_terms", "value": 1.0, "reason": "no_terms_required"})

    if TRIVIAL_ANSWER.match(text):
        checks.append({"check": "not_trivial", "value": 0.0, "reason": "bare_answer"})
    else:
        checks.append({"check": "not_trivial", "value": 1.0, "reason": "explained"})

    # Length is reported, never scored: padding buys nothing and terseness costs nothing.
    checks.append({"check": "length_flag", "value": 1.0, "reason": f"{words} words (not scored)"})

    score = 100
    for check in checks:
        score = int(score * check["value"])
    return {"score": score, "verdict": "pass" if score >= 80 else "weak", "checks": checks}


def score_response(fixture, response):
    """Backward-compatible 0-100 score + verdict for one fixture/answer pair."""
    detail = _evaluate(fixture, response)
    return detail["score"], detail["verdict"]


def dry_run(fixtures_dir):
    """Evaluate fixtures against the PROPOSED role assignments. No network, no hermes calls."""
    fixtures = load_dry_run_fixtures(fixtures_dir)
    if not fixtures:
        print(f"=== Model Optimization Lab (dry-run) ===\nNo fixtures in {fixtures_dir} — nothing scored.")
        return None

    print("=== LYTA Model Optimization Lab (dry-run, zero model calls) ===\n")
    results = []
    per_model = {}
    for fx in fixtures:
        role = fx["role"]
        model = FIXTURE_ASSIGNMENTS.get(role, "nvidia/nemotron-3.5-lightning:free")
        response = fx.get("reference", "")
        detail = _evaluate(fx, response)
        score, verdict = detail["score"], detail["verdict"]
        results.append({
            "role": role,
            "model": model,
            "prompt": fx["prompt"][:120],
            "expect": fx.get("expect"),
            "score": score,
            "verdict": verdict,
            "checks": detail["checks"],
        })
        per_model.setdefault(model, []).append(score)
        flag = "OK " if score >= 80 else "WEAK"
        print(f"  {flag} {role:12s} -> {model[:52]:54s} score={score:3d} ({verdict})")
        if verdict == "weak":
            failed = [c["check"] for c in detail["checks"] if c["value"] < 1.0]
            print(f"        failed checks: {', '.join(failed)}")

    if per_model:
        print("\n=== Reference-quality per proposed model ===")
        for model, scores in sorted(per_model.items()):
            print(f"  {len(scores):2d} checks  mean={sum(scores)/len(scores):5.1f}  {model}")

    out_path = str(REPO_ROOT / "llm_optimization_results.json")
    payload = {
        "project": "LYTA Trading Desk",
        "component": "LYTA Model Optimization Lab",
        "mode": "dry-run",
        "mode": "dry-run",
        "note": (
            "Scores fixture reference answers against their rubrics — this validates the "
            "fixtures and rubric, NOT live model ranking. Live mode scores clear decisions "
            "(direction reported, not penalised)."
        ),
        "results": results,
        "mean_score": round(sum(r["score"] for r in results) / len(results), 1) if results else 0,
    }
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"\nDry-run results written to: {out_path}")
    print("PATTERN PERSISTS")
    return payload

def decision_score(response):
    """Live-mode rubric: did the answer commit to a clear decision?

    Direction is reported, not scored — a role can correctly say 'stand down', so a
    negative-only answer must not be ranked below a positive one. Mixed answers lose
    credit for hedging; a one-word dodge scores zero.
    """
    text = (response or "").strip()
    if len(text.split()) < 2:
        return 0, "bare_answer"
    has_pos, has_neg = bool(DECISIVE.search(text)), bool(NEGATIVE.search(text))
    if has_pos and not has_neg:
        return 100, "positive_decision"
    if has_neg and not has_pos:
        return 100, "negative_decision"
    if has_pos and has_neg:
        return 50, "mixed_decision"
    return 0, "no_decision"


def _run_live(model, prompt, timeout=45):
    """Live evaluation: runs a real `hermes` call. NOT used by --dry-run."""
    import subprocess
    cmd = ["hermes", "--provider", "openrouter", "--model", model, "-z", prompt]
    env = os.environ.copy()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        output = r.stdout.strip()
        return output, r.returncode
    except Exception as e:
        return f"ERROR: {str(e)[:80]}", -1


def evaluate_model(model, prompt, timeout=45):
    """Run a single model-against-prompt test. Returns dict with status and output."""
    try:
        output, exit_code = _run_live(model, prompt, timeout=timeout)
        success = exit_code == 0 and len(output) > 0 and output not in ("ERROR", "TIMEOUT")
        return {
            "model": model,
            "status": "OK" if success else "FAIL/EMPTY",
            "response": output[:200],
            "exit_code": exit_code,
        }
    except Exception as e:
        return {"model": model, "status": f"ERROR: {str(e)[:80]}", "response": "", "exit_code": -1}
    finally:
        time.sleep(0.3)  # rate-limit friendliness


def main():
    if "--dry-run" in __import__("sys").argv:
        return dry_run(str(REPO_ROOT / "tests" / "fixtures" / "model_optimization"))
    print("=== LYTA Model Optimization Harness (LIVE — needs credentials, not zero-burn) ===\n")
    print(f"Testing {len(VERIFIED_MODELS)} verified models against {len(ROLE_PROMPTS)} role prompts\n")

    # Build results: model -> role -> {status, response}
    results = {m: {} for m in VERIFIED_MODELS}

    for model in VERIFIED_MODELS:
        print(f"  Model: {model}")
        for role, prompt in ROLE_PROMPTS.items():
            result = evaluate_model(model, prompt, timeout=45 if "researcher" in role.lower() or "portfolio" in role.lower() else 30)
            results[model][role] = result
            status_emoji = "✅" if result["status"] == "OK" else "❌"
            resp_preview = result["response"].replace('\n', ' ')[:80]
            print(f"    {status_emoji} {role:12s}: {resp_preview}")
        print()  # blank line between models

    # ── Rank models per role ───────────────────────────────────────────────────
    print("=== Model Rankings Per Role ===\n")
    for role in ROLE_PROMPTS:
        model_scores = []
        for model in VERIFIED_MODELS:
            r = results[model].get(role, {"status": "FAIL"})
            if r["status"] == "OK":
                # Rubric score: clear decision, direction reported not penalised.
                # Response length is not a signal — padding must not win.
                score, reason = decision_score(r["response"])
                r["score"], r["reason"] = score, reason
                model_scores.append((model, score, r["response"][:60]))
            else:
                model_scores.append((model, 0, "FAIL"))

        # Sort: OK first (score desc), then FAIL
        model_scores.sort(key=lambda x: (0 if x[1] > 0 else 1, x[1]), reverse=True)

        print(f"Role: {role}")
        for i, (model, score, preview) in enumerate(model_scores, 1):
            marker = " ⭐" if i <= 3 else ""
            print(f"  {i:2d}. {model}{marker}: {preview}")
        print()

    # ── Recommendation summary ────────────────────────────────────────────────
    print("=== Recommended Model Per Role (Top 1) ===\n")
    recommendations = {}
    for role in ROLE_PROMPTS:
        model_scores = []
        for model in VERIFIED_MODELS:
            r = results[model].get(role, {"status": "FAIL"})
            if r["status"] == "OK":
                score, _reason = decision_score(r["response"])
                model_scores.append((model, score))
            else:
                model_scores.append((model, 0))
        model_scores.sort(key=lambda x: (0 if x[1] > 0 else 1, x[1]), reverse=True)
        top_model = model_scores[0][0] if model_scores else "UNTESTED"
        recommendations[role] = top_model
        print(f"  {role:12s} → {top_model}")

    # Save full results for governance audit
    output_path = str(REPO_ROOT / "llm_optimization_results.json")
    with open(output_path, "w") as f:
        json.dump({"results": results, "recommendations": recommendations}, f, indent=2)
    print(f"\nFull results written to: {output_path}")

    # Governance check: all models key-free (Step 2 NeMo guard)
    print("\n=== Governance NeMo Guard Check ===")
    hermes_home = os.environ.get("HERMES_HOME")
    env_file = Path(hermes_home).expanduser() / ".env" if hermes_home else REPO_ROOT / ".env"
    env_keys = ("OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GROK_BOT_TOKEN")
    present_env = [key for key in env_keys if os.environ.get(key)]
    if present_env:
        key_status = "REVIEW (" + ", ".join(present_env) + " is set)"
    elif env_file.is_file():
        content = env_file.read_text().lower()
        key_status = (
            "REVIEW"
            if ("openrouter" in content or "api_key" in content)
            else "NO MATCHES IN CHECKED FILE"
        )
    else:
        key_status = "UNKNOWN (no env file checked)"
    print(f"Credential check: {key_status}")
    print("PATTERN PERSISTS")


if __name__ == "__main__":
    main()
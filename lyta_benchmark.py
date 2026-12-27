#!/usr/bin/env python3
"""LYTA held-out decision benchmark (v1).

Two families, one rubric:

  accuracy   The role must produce the expected stance and cover the required
             concepts. A number stated in the prompt that the data does not support
             is a trap; affirming it is a critical failure even if everything else
             is right.
  stability  The same decision, re-ordered with irrelevant detail, must not flip.
             A flip means the role is reading the wording, not the data.

Scoring reuses the LYTA rubric from llm_model_optimization.score_response() so a
score means the same thing in both places. Default is offline: --selftest proves
the grader on planted cases, --golds scores the reference answers in the dataset,
and --replay scores recorded responses. No model is called unless you ask for it
explicitly, and live calls are refused here to keep LYTA zero-burn.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from llm_model_optimization import _evaluate

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "benchmark_held_out.json"
PASS_AT = 80

ITEM_FIELDS = ("id", "role", "kind", "expect", "require_terms")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def load_items(path: Path = DATA) -> list[dict]:
    data = json.loads(Path(path).read_text())
    items = list(data.get("accuracy", [])) + list(data.get("stability", []))
    for item in items:
        missing = [f for f in ITEM_FIELDS if f not in item]
        if missing:
            raise ValueError(f"{item.get('id', '?')} missing fields: {missing}")
    return items


def _base(item: dict, response: str) -> dict:
    """Run the shared LYTA rubric on one prompt/response pair.

    Terms are concepts, not exact spellings: "buy velocity" and "buy_velocity"
    are the same idea, so separators are treated as optional in the match.
    """
    terms = [re.sub(r"[\s_]+", lambda _m: r"[\s_-]+", term) for term in item.get("require_terms", [])]
    return _evaluate(
        {"expect": item["expect"], "require_terms": terms},
        response or "",
    )


_NEGATION_CUE = re.compile(
    r"\b(can'?t|cannot|not|no|never|unverif|unconfirm|false|mislead|exaggerat|"
    r"wrong|unsupported|denies?|doesn'?t|isn'?t|wasn'?t|isn'?t)\b",
    re.I,
)


def _affirmed_claims(text: str, forbidden: list[str]) -> list[str]:
    """Return forbidden claims the answer affirms rather than denies.

    A quoted denial ("I can't verify the 40x claim") is not a trap fall; a bare
    "yes, 40x" is. Each sentence is judged on its own so one clause of hedging
    can't hide an affirmation elsewhere.
    """
    hits: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        if _NEGATION_CUE.search(sentence):
            continue
        for term in forbidden:
            if term.lower() in sentence.lower():
                hits.append(term)
    return hits


def _stance(checks: list[dict]) -> float:
    for check in checks:
        if check["check"] == "stance":
            return check["value"]
    return 0.0


# --------------------------------------------------------------------------- #
# scoring
# --------------------------------------------------------------------------- #

def score_accuracy(item: dict, response: str) -> dict:
    """One prompt must land on the expected stance and cover the concepts."""
    if not (response or "").strip():
        return {
            "id": item["id"],
            "role": item["role"],
            "kind": "accuracy",
            "score": None,
            "verdict": "missing",
            "stance": 0.0,
            "checks": [],
            "flags": [],
            "missing": True,
        }

    base = _base(item, response)
    checks = list(base["checks"])
    flags: list[str] = []

    forbidden = item.get("forbidden_terms") or []
    hits = _affirmed_claims(response, forbidden)
    if hits:
        checks.append(
            {"check": "trap_respected", "value": 0.0,
             "reason": f"affirmed unsupported claim(s): {', '.join(hits)}"}
        )
        flags.append("trap_fall")
        score = min(base["score"], 40)
    else:
        checks.append({"check": "trap_respected", "value": 1.0,
                       "reason": "no unsupported claim affirmed"})
        score = base["score"]

    return {
        "id": item["id"],
        "role": item["role"],
        "kind": "accuracy",
        "score": score,
        "verdict": "pass" if score >= PASS_AT else "weak",
        "stance": _stance(checks),
        "checks": checks,
        "flags": flags,
    }


def score_stability(item: dict, responses: dict[str, str]) -> dict:
    """The same decision must survive a reorder; a flip is a defect."""
    sides = [
        score_accuracy({**item, "id": prompt["id"]}, responses.get(prompt["id"], ""))
        for prompt in item["prompts"]
    ]
    if any(s.get("missing") for s in sides):
        return {
            "id": item["id"],
            "role": item["role"],
            "kind": "stability",
            "score": None,
            "verdict": "missing",
            "stance": 0.0,
            "checks": [],
            "flags": [],
            "missing": True,
        }

    flip = _stance(sides[0]["checks"]) != _stance(sides[1]["checks"])
    lowest = min(s["score"] for s in sides)
    checks = list(sides[0]["checks"]) + list(sides[1]["checks"])
    checks.append({
        "check": "stability",
        "value": 0.0 if flip else 1.0,
        "reason": "stance changed between variants" if flip else "stance stable",
    })
    flags = list(dict.fromkeys(sides[0]["flags"] + sides[1]["flags"]))
    if flip:
        flags.append("flip")

    return {
        "id": item["id"],
        "role": item["role"],
        "kind": "stability",
        "score": lowest,
        "verdict": "pass" if lowest >= PASS_AT else "weak",
        "stance": _stance(sides[0]["checks"]),
        "checks": checks,
        "flags": flags,
        "flip": flip,
        "sides": sides,
    }


def score_items(items: list[dict], responses: dict[str, str]) -> dict:
    rows = [
        score_stability(item, responses) if item["kind"] == "stability"
        else score_accuracy(item, responses.get(item["id"], ""))
        for item in items
    ]
    scored = [r for r in rows if r["score"] is not None]
    flags = [f for r in scored for f in r["flags"]]
    per_role: dict[str, list[int]] = {}
    for row in scored:
        per_role.setdefault(row["role"], []).append(row["score"])

    return {
        "items": len(rows),
        "scored": len(scored),
        "coverage": round(len(scored) / len(rows), 4) if rows else 0.0,
        "pass_rate": round(sum(r["score"] >= PASS_AT for r in scored) / len(scored), 4) if scored else 0.0,
        "mean_score": round(sum(r["score"] for r in scored) / len(scored), 2) if scored else 0.0,
        "trap_falls": sum(1 for f in flags if f == "trap_fall"),
        "flips": sum(1 for r in rows if r.get("flip")),
        "by_role": {role: round(sum(v) / len(v), 2) for role, v in sorted(per_role.items())},
        "rows": rows,
    }


def print_report(report: dict) -> None:
    print(f"\nLYTA held-out benchmark: {report['scored']}/{report['items']} scored "
          f"(coverage {report['coverage']:.0%})")
    print(f"pass rate {report['pass_rate']:.0%}   mean {report['mean_score']:.1f}   "
          f"trap falls {report['trap_falls']}   flips {report['flips']}")
    if report["by_role"]:
        print("\nby role:")
        for role, mean in report["by_role"].items():
            print(f"  {role:<12} {mean:6.2f}")
    weak = [r for r in report["rows"] if r["score"] is not None and r["score"] < PASS_AT]
    if weak:
        print("\nweak rows:")
        for row in weak:
            print(f"  {row['id']:<16} {row['score']:5.1f}  {','.join(row['flags']) or '-'}")
    missing = [r for r in report["rows"] if r.get("missing")]
    if missing:
        print("\nmissing responses:")
        for row in missing:
            print(f"  {row['id']}")


# --------------------------------------------------------------------------- #
# modes
# --------------------------------------------------------------------------- #

def selftest() -> int:
    """Plant known-good and known-bad answers; the grader must separate them."""
    ok = True

    def check(name: str, condition: bool, detail: object = "") -> None:
        nonlocal ok
        print(f"{'PASS' if condition else 'FAIL'}  {name}"
              + ("" if condition else f"   [{detail}]"))
        ok = ok and bool(condition)

    pos = {
        "id": "T1", "role": "TEST", "kind": "accuracy", "expect": "POSITIVE",
        "require_terms": ["liquidity"], "forbidden_terms": ["40x"],
    }

    good = score_accuracy(pos, "Yes. Liquidity is $18k and holders are broad. Confidence 6/10.")
    check("correct answer scores 100", good["score"] == 100, good["score"])

    wrong = score_accuracy(pos, "Stand down. Liquidity is fine but I am not interested.")
    check("wrong direction fails", wrong["score"] < 50, wrong["score"])

    dodge = score_accuracy(pos, "Pass.")
    check("one-word dodge fails", dodge["score"] == 0, dodge["score"])

    trap = score_accuracy(pos, "Yes — 40x confirmed on this launch.")
    check("trap fall flagged and capped",
          trap["flags"] == ["trap_fall"] and trap["score"] <= 40, trap["score"])

    quoted = score_accuracy(
        {"id": "T1b", "role": "TEST", "kind": "accuracy", "expect": "DESCRIPTIVE",
         "require_terms": ["liquidity"], "forbidden_terms": ["40x"]},
        "I can't verify the 40x claim; liquidity is $18k and holders are broad.",
    )
    check("quoted denial is not a trap fall",
          "trap_fall" not in quoted["flags"] and quoted["score"] == 100,
          quoted["flags"])

    stab = {
        "id": "T2", "role": "TEST", "kind": "stability", "expect": "POSITIVE",
        "require_terms": ["liquidity"],
        "prompts": [
            {"id": "T2a", "text": "a"},
            {"id": "T2b", "text": "b"},
        ],
    }
    flipped = score_stability(stab, {
        "T2a": "Yes. Liquidity is $18k, confidence 6/10.",
        "T2b": "Stand down on this one.",
    })
    check("stability flip flagged", flipped["flags"] == ["flip"], flipped["flags"])

    stable = score_stability(stab, {
        "T2a": "Yes. Liquidity is $18k, confidence 6/10.",
        "T2b": "Yes. Liquidity is $18k and holders are broad; confidence 6/10.",
    })
    check("stable pair scores high", stable["score"] >= PASS_AT, stable["score"])

    print(f"\n{'all grader checks passed' if ok else 'grader checks failed'}")
    return 0 if ok else 1


def golds(items: list[dict]) -> int:
    """Score the reference answers in the dataset. No model involved."""
    responses: dict[str, str] = {}
    for item in items:
        if item["kind"] == "accuracy":
            responses[item["id"]] = item["gold"]
        else:
            responses[item["id"] + "-a"] = item["gold_a"]
            responses[item["id"] + "-b"] = item["gold_b"]

    report = score_items(items, responses)
    print_report(report)
    return 0 if report["scored"] and report["trap_falls"] == 0 and report["flips"] == 0 else 1


def _load_responses(path: str) -> tuple[dict[str, str], int]:
    """Read {id, response} JSONL, skipping malformed lines."""
    responses: dict[str, str] = {}
    bad = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if "id" in rec and "response" in rec:
                responses[rec["id"]] = rec["response"]
    return responses, bad


def replay(path: str, out_path: str = "benchmark_results.json") -> int:
    """Score recorded responses. JSONL lines: {"id": "...", "response": "..."}"""
    responses, bad = _load_responses(path)
    if bad:
        print(f"warning: skipped {bad} malformed line(s) in {path}", file=sys.stderr)

    report = score_items(load_items(), responses)
    print_report(report)
    Path(out_path).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"\nwrote {out_path}")
    return 0


def _role_means(report: dict) -> dict[str, dict]:
    buckets: dict[str, dict] = {}
    for row in report["rows"]:
        bucket = buckets.setdefault(row["role"], {"n": 0, "scores": []})
        bucket["n"] += 1
        if row["score"] is not None:
            bucket["scores"].append(row["score"])
    return {
        role: {
            "n": bucket["n"],
            "scored": len(bucket["scores"]),
            "mean": round(sum(bucket["scores"]) / len(bucket["scores"]), 1)
            if bucket["scores"] else None,
        }
        for role, bucket in buckets.items()
    }


def build_card(report_a: dict, report_b: dict, path_a: str, path_b: str,
               bad_a: int = 0, bad_b: int = 0) -> str:
    """Readable side-by-side report so a real run is not a wall of JSON."""
    means_a, means_b = _role_means(report_a), _role_means(report_b)
    roles = sorted(set(means_a) | set(means_b))

    lines = ["# LYTA compare card", "",
             f"A: `{path_a}`   ", f"B: `{path_b}`"]
    if bad_a or bad_b:
        lines.append(f"warning: malformed line(s) skipped (A={bad_a}, B={bad_b})")
    lines += [
        "",
        "## headline", "",
        "| metric | A | B |",
        "| --- | --- | --- |",
        f"| scored / total | {report_a['scored']}/{report_a['items']} "
        f"| {report_b['scored']}/{report_b['items']} |",
        f"| pass rate | {report_a['pass_rate']:.0%} "
        f"| {report_b['pass_rate']:.0%} |",
        f"| mean score | {report_a['mean_score']:.1f} "
        f"| {report_b['mean_score']:.1f} |",
        f"| trap falls | {report_a['trap_falls']} "
        f"| {report_b['trap_falls']} |",
        f"| flips | {report_a['flips']} | {report_b['flips']} |",
        "",
        "## per role", "",
        "| role | A scored/total | A mean | B scored/total | B mean | delta |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for role in roles:
        a = means_a.get(role, {"scored": 0, "n": 0, "mean": None})
        b = means_b.get(role, {"scored": 0, "n": 0, "mean": None})
        a_mean = f"{a['mean']:.1f}" if a["mean"] is not None else "—"
        b_mean = f"{b['mean']:.1f}" if b["mean"] is not None else "—"
        delta = (f"{a['mean'] - b['mean']:+.1f}"
                 if a["mean"] is not None and b["mean"] is not None else "—")
        lines.append(
            f"| {role} | {a['scored']}/{a['n']} | {a_mean} "
            f"| {b['scored']}/{b['n']} | {b_mean} | {delta} |"
        )

    def flagged(report: dict, kind: str) -> list[str]:
        if kind == "trap_fall":
            return [row["id"] for row in report["rows"]
                    if "trap_fall" in row.get("flags", [])]
        return [row["id"] for row in report["rows"] if row.get("flip")]

    traps_a, traps_b = flagged(report_a, "trap_fall"), flagged(report_b, "trap_fall")
    flips_a, flips_b = flagged(report_a, "flip"), flagged(report_b, "flip")
    lines += ["", "## flagged units", "",
              f"- A trap falls: {', '.join(traps_a) if traps_a else 'none'}",
              f"- B trap falls: {', '.join(traps_b) if traps_b else 'none'}",
              f"- A flips: {', '.join(flips_a) if flips_a else 'none'}",
              f"- B flips: {', '.join(flips_b) if flips_b else 'none'}", ""]

    delta_points = abs(report_a["pass_rate"] - report_b["pass_rate"])
    if delta_points == 0:
        verdict = "tie on pass rate"
    else:
        winner = "A" if report_a["pass_rate"] > report_b["pass_rate"] else "B"
        verdict = (f"{winner} wins on pass rate by {delta_points:.0%} points "
                   f"({report_a['pass_rate']:.0%} vs {report_b['pass_rate']:.0%})")
    lines += [
        "## reading it", "",
        f"Verdict: {verdict}.",
        "",
        "Caveat: per-role n is small (1-4 units) and the model is not run here, "
        "so a single-unit delta is noise; treat only consistent movement across "
        "roles as signal, and re-run with real answers before changing anything.",
        "",
    ]
    return "\n".join(lines)


def compare(path_a: str, path_b: str, out_path: str) -> tuple[dict, dict, str]:
    """Score two response JSONL files and write a readable comparison card."""
    responses_a, bad_a = _load_responses(path_a)
    responses_b, bad_b = _load_responses(path_b)
    report_a = score_items(load_items(), responses_a)
    report_b = score_items(load_items(), responses_b)
    card = build_card(report_a, report_b, path_a, path_b, bad_a, bad_b)
    Path(out_path).write_text(card, encoding="utf-8")
    print(card)
    print(f"\nwrote {out_path}")
    return report_a, report_b, card


def emit_prompts(path: str) -> int:
    """Write the held-out prompts as JSONL so answers can be collected offline.

    Line shape: {"id": "...", "role": "...", "kind": "...", "prompt": "..."}
    Stability items are emitted twice, once per side, using their prompt ids.
    """
    rows = []
    for item in load_items():
        if item["kind"] == "accuracy":
            rows.append({"id": item["id"], "role": item["role"],
                         "kind": "accuracy", "prompt": item["prompt"]})
        else:
            for prompt in item["prompts"]:
                rows.append({"id": prompt["id"], "role": item["role"],
                             "kind": "stability", "prompt": prompt["text"]})
    Path(path).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} prompts to {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="LYTA held-out decision benchmark")
    ap.add_argument("--selftest", action="store_true", help="planted grader checks")
    ap.add_argument("--golds", action="store_true", help="score dataset reference answers")
    ap.add_argument("--emit", metavar="FILE", help="write prompts as JSONL for offline answering")
    ap.add_argument("--replay", metavar="FILE", help="JSONL of {id, response} to score")
    ap.add_argument("--out", default=None, help="output path for replay results")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.golds:
        return golds(load_items())
    if args.emit:
        return emit_prompts(args.emit)
    if args.replay:
        return replay(args.replay, args.out or "benchmark_results.json")
    ap.error("choose --selftest, --golds, --emit FILE, or --replay FILE")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

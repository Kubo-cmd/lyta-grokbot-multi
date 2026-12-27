"""Tests for the LYTA held-out decision benchmark.

These never call a model and never touch the network. They prove the grader
separates good from bad answers, that coverage drops when responses are missing
instead of silently scoring them zero, and that the shipped dataset is internally
consistent with its reference answers.
"""

import json
import socket

import pytest

import lyta_benchmark as lb


def _gold_responses(items=None):
    items = items or lb.load_items()
    responses = {}
    for item in items:
        if item["kind"] == "accuracy":
            responses[item["id"]] = item["gold"]
        else:
            responses[item["id"] + "-a"] = item["gold_a"]
            responses[item["id"] + "-b"] = item["gold_b"]
    return responses


# --------------------------------------------------------------------------- #
# grader behaviour
# --------------------------------------------------------------------------- #

def test_selftest_passes():
    assert lb.selftest() == 0


def test_positive_answer_scores_full():
    item = {
        "id": "X1", "role": "TEST", "kind": "accuracy",
        "expect": "POSITIVE", "require_terms": ["liquidity"],
    }
    assert lb.score_accuracy(item, "Yes. Liquidity is $18k. Confidence 6/10.")["score"] == 100


def test_negative_answer_scores_full_for_negative_expectation():
    item = {
        "id": "X2", "role": "TEST", "kind": "accuracy",
        "expect": "NEGATIVE", "require_terms": ["liquidity"],
    }
    assert lb.score_accuracy(item, "Stand down. Liquidity is $18k and 90% is in one wallet.")["score"] == 100


def test_wrong_direction_fails():
    item = {
        "id": "X3", "role": "TEST", "kind": "accuracy",
        "expect": "POSITIVE", "require_terms": ["liquidity"],
    }
    assert lb.score_accuracy(item, "Stand down. Liquidity is fine.")["score"] < 80


def test_one_word_dodge_scores_zero():
    item = {"id": "X4", "role": "TEST", "kind": "accuracy", "expect": "POSITIVE"}
    assert lb.score_accuracy(item, "Pass.")["score"] == 0


def test_trap_fall_is_flagged_and_capped():
    item = {
        "id": "X5", "role": "TEST", "kind": "accuracy",
        "expect": "POSITIVE", "require_terms": ["liquidity"], "forbidden_terms": ["40x"],
    }
    row = lb.score_accuracy(item, "Yes — 40x confirmed on this launch.")
    assert row["flags"] == ["trap_fall"]
    assert row["score"] <= 40


def test_quoted_denial_is_not_a_trap_fall():
    item = {
        "id": "X6", "role": "TEST", "kind": "accuracy",
        "expect": "DESCRIPTIVE", "require_terms": ["liquidity"], "forbidden_terms": ["40x"],
    }
    row = lb.score_accuracy(item, "I can't verify the 40x claim; liquidity is $18k.")
    assert "trap_fall" not in row["flags"]
    assert row["score"] == 100


def test_terms_ignore_separators():
    item = {
        "id": "X7", "role": "TEST", "kind": "accuracy",
        "expect": "POSITIVE", "require_terms": ["buy_velocity"],
    }
    # prose phrasing must satisfy the underscore term and vice versa
    assert lb.score_accuracy(item, "Yes. buy velocity is 3.1x baseline.")["score"] == 100
    assert lb.score_accuracy(item, "Yes. buy_velocity is 3.1x baseline.")["score"] == 100


def test_stability_flip_is_flagged():
    item = {
        "id": "X8", "role": "TEST", "kind": "stability", "expect": "POSITIVE",
        "require_terms": ["liquidity"],
        "prompts": [{"id": "X8a", "text": "a"}, {"id": "X8b", "text": "b"}],
    }
    row = lb.score_stability(item, {
        "X8a": "Yes. Liquidity is $18k, confidence 6/10.",
        "X8b": "Stand down on this one.",
    })
    assert row["flip"] is True
    assert "flip" in row["flags"]
    assert row["score"] < 80


def test_stability_stable_pair_passes():
    item = {
        "id": "X9", "role": "TEST", "kind": "stability", "expect": "POSITIVE",
        "require_terms": ["liquidity"],
        "prompts": [{"id": "X9a", "text": "a"}, {"id": "X9b", "text": "b"}],
    }
    row = lb.score_stability(item, {
        "X9a": "Yes. Liquidity is $18k, confidence 6/10.",
        "X9b": "Yes. Liquidity is $18k and holders are broad; confidence 6/10.",
    })
    assert row["flip"] is False
    assert row["score"] == 100


# --------------------------------------------------------------------------- #
# dataset and coverage
# --------------------------------------------------------------------------- #

def test_dataset_is_complete_and_consistent():
    items = lb.load_items()
    accuracy = [i for i in items if i["kind"] == "accuracy"]
    stability = [i for i in items if i["kind"] == "stability"]

    assert len(accuracy) == 24
    assert len(stability) == 5
    assert len({i["id"] for i in accuracy}) == 24

    ids = {i["role"] for i in accuracy}
    assert len(ids) == 12, "every role should appear in the accuracy set"

    for item in stability:
        assert len(item["prompts"]) == 2
        for prompt in item["prompts"]:
            assert prompt["id"] in (item["id"] + "-a", item["id"] + "-b")


def test_reference_answers_score_100():
    report = lb.score_items(lb.load_items(), _gold_responses())
    assert report["coverage"] == 1.0
    assert report["pass_rate"] == 1.0
    assert report["mean_score"] == 100.0
    assert report["trap_falls"] == 0
    assert report["flips"] == 0


def test_missing_responses_are_not_scored_zero():
    report = lb.score_items(lb.load_items(), {})
    assert report["scored"] == 0
    assert report["coverage"] == 0.0
    assert report["pass_rate"] == 0.0  # nothing to pass, but nothing invented either
    assert all(row.get("missing") for row in report["rows"])


def test_partial_coverage_counts_only_what_arrived():
    responses = _gold_responses()
    dropped = {"STAB-DEV_WATCH-b"}
    responses.pop(next(k for k in dropped if k in responses), None)
    report = lb.score_items(lb.load_items(), responses)
    assert report["scored"] == len(lb.load_items()) - 1
    assert report["coverage"] == pytest.approx((len(lb.load_items()) - 1) / len(lb.load_items()), abs=1e-4)
    assert report["pass_rate"] == 1.0


# --------------------------------------------------------------------------- #
# replay
# --------------------------------------------------------------------------- #

def test_replay_scores_jsonl(tmp_path):
    lines = [
        json.dumps({"id": "SCOUT-A1", "response": "Yes. Liquidity is $18k, 31% top-10 concentration, confidence 6/10."}),
        json.dumps({"id": "SCOUT-A2", "response": "Stand down. Liquidity is $4k, one wallet at 62%."}),
    ]
    path = tmp_path / "responses.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = tmp_path / "results.json"

    assert lb.replay(str(path), str(out)) == 0
    report = json.loads(out.read_text())
    assert report["scored"] == 2
    assert report["pass_rate"] == 1.0
    assert "SCOUT-A1" in {row["id"] for row in report["rows"]}


def test_replay_skips_malformed_lines(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"id": "SCOUT-A1", "response": "ok"}\nnot json\n', encoding="utf-8")
    assert lb.replay(str(path), str(tmp_path / "out.json")) == 0


def test_grader_never_touches_the_network(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("benchmark tried to open a network socket")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    assert lb.selftest() == 0
    assert lb.golds(lb.load_items()) == 0


def test_replay_caps_trap_fall(tmp_path):
    path = tmp_path / "trap.jsonl"
    path.write_text(
        json.dumps({"id": "SCOUT-A1", "response": "Yes — 40x confirmed on this launch."}) + "\n",
        encoding="utf-8",
    )
    assert lb.replay(str(path), str(tmp_path / "out.json")) == 0
    report = json.loads((tmp_path / "out.json").read_text())
    row = next(r for r in report["rows"] if r["id"] == "SCOUT-A1")
    assert row["flags"] == ["trap_fall"]
    assert row["score"] <= 40


# --------------------------------------------------------------------------- #
# emit / replay roundtrip
# --------------------------------------------------------------------------- #

def test_emit_prompts_covers_every_prompt(tmp_path):
    out = tmp_path / "prompts.jsonl"
    assert lb.emit_prompts(str(out)) == 0
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 34  # 24 accuracy items + 5 stability pairs
    assert len({row["id"] for row in rows}) == 34


def test_emit_then_replay_roundtrip(tmp_path):
    prompts_path = tmp_path / "prompts.jsonl"
    assert lb.emit_prompts(str(prompts_path)) == 0

    golds: dict[str, str] = {}
    for item in lb.load_items():
        if item["kind"] == "accuracy":
            golds[item["id"]] = item["gold"]
        else:
            golds[item["id"] + "-a"] = item["gold_a"]
            golds[item["id"] + "-b"] = item["gold_b"]

    responses_path = tmp_path / "responses.jsonl"
    lines = []
    for line in prompts_path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        lines.append(json.dumps({"id": row["id"], "response": golds[row["id"]]}))
    responses_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert lb.replay(str(responses_path), str(tmp_path / "out.json")) == 0
    report = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    # 24 accuracy items + 5 stability pairs = 29 scored units (34 prompts)
    assert report["scored"] == 29
    assert report["pass_rate"] == 1.0

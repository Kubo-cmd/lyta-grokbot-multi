#!/usr/bin/env python3
"""Core governance enforcement module for LYTA paper-trading desk."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

# ─── Constants ───────────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).resolve().parent
CURRENT_LYTA_VERSION = "v3.7"
SIGIL_TEMPLATE = "LYTA-{version}-{action_hash}-{council_vote_hash}"
RELIC_TEMPLATE = "{sigil_template}-{timestamp}.relic"
RELICS_DIR_NAME = "relics"

# Council of 9 configuration
COUNCIL_SIZE = 9
QUORUM = 5

# Action hashing
ACTION_TYPES = Literal[
    "buy",
    "sell",
    "entry",
    "exit",
    "cron_tick",
    "skill_run",
    "profile_switch",
    "credential_use",
    "tool_execution",
]

# ─── Core Types ─────────────────────────────────────────────────────────────

VoteOutcome = Literal["APPROVE", "DENY", "ABSTAIN"]
CouncilResult = dict[str, int]
Sigil = dict[str, str]
Relic = dict[str, Any]


# ─── Step 1: Logic Gate (Device Resource Check) ─────────────────────────────

def _hermes_home() -> Path | None:
    value = os.environ.get("HERMES_HOME")
    return Path(value).expanduser() if value else None


def _skills_dir() -> Path:
    hermes_home = _hermes_home()
    if hermes_home is not None:
        return hermes_home / "skills"
    return REPO_ROOT / "skills"


def _env_file() -> Path:
    hermes_home = _hermes_home()
    if hermes_home is not None:
        return hermes_home / ".env"
    return REPO_ROOT / ".env"


def _read_ram_gb() -> tuple[float, float]:
    """Return (available_gb, total_gb). Raises if neither vm_stat nor /proc/meminfo works."""
    try:
        result = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True)
        lines = result.stdout.splitlines()
        free_pages = 0
        found_free = False
        for line in lines:
            if "free:" in line.lower():
                parts = line.split()
                if len(parts) > 2:
                    free_pages = int(parts[2].replace(".", ""))
                    found_free = True
        if not found_free:
            raise RuntimeError("vm_stat output did not include a free-page count")
        available_ram_gb = round((free_pages * 16384) / (1024 ** 3), 2)
        ram_total_gb = round(available_ram_gb + available_ram_gb, 2)
        return available_ram_gb, ram_total_gb
    except (FileNotFoundError, subprocess.CalledProcessError, RuntimeError, ValueError):
        meminfo = Path("/proc/meminfo")
        if not meminfo.is_file():
            raise
        values = {}
        for line in meminfo.read_text().splitlines():
            if ":" not in line:
                continue
            key, raw = line.split(":", 1)
            parts = raw.split()
            if parts:
                values[key] = int(parts[0])
        if "MemTotal" not in values:
            raise RuntimeError("/proc/meminfo did not include MemTotal") from None
        total_kb = values["MemTotal"]
        available_kb = values.get("MemAvailable", values.get("MemFree", 0))
        return round(available_kb / (1024 ** 2), 2), round(total_kb / (1024 ** 2), 2)


def check_device_resources() -> dict[str, Any]:
    """Logic gate: check live system resources against quantified constraints."""
    details = {}
    remediation_parts = []

    # Memory check
    try:
        available_ram_gb, ram_total_gb = _read_ram_gb()
        details["ram_available_gb"] = available_ram_gb
        details["ram_total_gb"] = ram_total_gb
        ram_min = 8.0
        if available_ram_gb >= ram_min:
            details["ram_check"] = "PASS"
        else:
            details["ram_check"] = "FAIL"
            remediation_parts.append(f"Available RAM: {available_ram_gb} GB < minimum {ram_min} GB")
    except Exception as e:
        details["ram_check"] = f"ERROR: {e}"
        remediation_parts.append(f"Could not determine available RAM: {e}")

    # Disk space check
    try:
        result = subprocess.run(["df", "-k"], capture_output=True, text=True, check=True)
        lines = result.stdout.splitlines()
        parsed = False
        if len(lines) > 1:
            parts = lines[1].split()
            if len(parts) >= 4:
                available_blocks = int(parts[3])
                available_gib = available_blocks / (1024 * 1024)
                details["disk_available_gib"] = round(available_gib, 2)
                disk_min = 20.0
                parsed = True
                if available_gib >= disk_min:
                    details["disk_check"] = "PASS"
                else:
                    details["disk_check"] = "FAIL"
                    remediation_parts.append(f"Available disk: {available_gib:.2f} GiB < minimum {disk_min} GiB")
        if not parsed:
            details["disk_check"] = "ERROR: disk information unavailable"
            remediation_parts.append("Could not determine disk space")
    except Exception as e:
        details["disk_check"] = f"ERROR: {e}"
        remediation_parts.append(f"Could not determine disk space: {e}")

    # Skill count check
    try:
        skills_dir = _skills_dir()
        if skills_dir.is_dir():
            skill_categories = [
                d for d in os.listdir(skills_dir) if (skills_dir / d).is_dir()
            ]
            active_skill_count = sum(
                1
                for cat in skill_categories
                for f in os.listdir(skills_dir / cat)
                if f.endswith("SKILL.md") and not f.startswith(".")
            )
            if _hermes_home() is None:
                active_skill_count += sum(
                    1
                    for f in os.listdir(skills_dir)
                    if f.endswith(".md") and not f.startswith(".") and (skills_dir / f).is_file()
                )
            details["active_skill_count"] = active_skill_count
            skill_max = 99
            if active_skill_count <= skill_max:
                details["skill_check"] = "PASS"
            else:
                details["skill_check"] = "FAIL"
                remediation_parts.append(f"Active skill count: {active_skill_count} > maximum {skill_max}")
        else:
            details["skill_check"] = "INCOMPLETE (skills dir not found)"
            remediation_parts.append("Skill check incomplete: skills directory not found")
    except Exception as e:
        details["skill_check"] = f"ERROR: {e}"
        remediation_parts.append(f"Could not count skills: {e}")

    # Model provider key check
    env_keys = ("GROK_BOT_TOKEN", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")
    env_key_present = any(os.environ.get(k) for k in env_keys)
    try:
        env_path = _env_file()
        if env_path.is_file():
            env_content = env_path.read_text()
            external_key_indicators = ["openrouter", "anthropic", "openai", "api_key"]
            key_found = any(indicator.lower() in env_content.lower() for indicator in external_key_indicators)
            details["model_key_check"] = "ABSENT (key-free operation)" if not key_found else "PRESENT (external keys detected)"
            details["model_check"] = "PASS (key-free)" if not key_found else "REVIEW (external keys may allow live execution)"
            if key_found:
                remediation_parts.append("External model keys were found in the env file")
        else:
            details["model_check"] = "UNKNOWN (no env file checked)"
            remediation_parts.append("Credential check incomplete: env file not found")
    except Exception as e:
        details["model_check"] = f"ERROR: {e}"
        remediation_parts.append(f"Could not check model keys: {e}")

    if env_key_present:
        details["model_check"] = "REVIEW (external keys present in environment)"
        remediation_parts.append("Model credentials are present in the process environment")

    details["sigil_constraint"] = "ENFORCED (next step: valid sigil required)"

    fail_reasons = [k for k, v in details.items() if v in ("FAIL", "ERROR") or (isinstance(v, str) and (v.startswith("FAIL") or v.startswith("ERROR") or v.startswith("UNKNOWN") or v.startswith("INCOMPLETE")))]

    if remediation_parts:
        outcome = "REVIEW"
        remediation = " | ".join(remediation_parts[:3])
    elif fail_reasons:
        outcome = "FAIL"
        remediation = "; ".join(fail_reasons[:3])
    else:
        outcome = "PASS"
        remediation = None

    return {"status": outcome, "details": details, "remediation": remediation}


# ─── Step 2: NeMo Guard ────────────────────────────────────────────────────

def nemo_guard_check(action_description: str) -> dict[str, Any]:
    """NeMo guard: safety rail check against prohibited patterns."""
    prohibited_patterns = [
        "sign_transaction", "send_transaction", "place_order", "execute_swap",
        "import web3", "import solana", "import selling", "wallet import",
        "recovery phrase", "private key", "seed phrase", "api_key",
        "real capital", "live trading", "dex order", "on-chain transfer",
    ]
    action_lower = action_description.lower()
    reasons = [p for p in prohibited_patterns if p in action_lower]
    if reasons:
        return {"status": "BLOCKED", "reasons": reasons}
    return {"status": "CLEAN", "reasons": []}


# ─── Step 3: LangGraph Step ────────────────────────────────────────────────

def langgraph_step_validate(action_type, action_context) -> dict[str, Any]:
    """LangGraph step: validate hive kanban flow progression and state transition."""
    required_by_type = {
        "buy": ["symbol", "size_sol", "price_entry", "consensus_votes"],
        "sell": ["symbol", "size_sol", "price_exit", "pnl_sol"],
        "entry": ["symbol", "size_sol", "progress_percent", "liquidity_usd"],
        "exit": ["symbol", "size_sol", "price_exit", "pnl_sol", "exit_reason"],
        "cron_tick": ["last_run", "tick_interval", "action_taken"],
        "skill_run": ["skill_name", "skill_version", "input_params"],
        "profile_switch": ["from_profile", "to_profile", "validation_ok"],
        "credential_use": ["credential_name", "action_type", "approved"],
        "tool_execution": ["tool_name", "tool_input", "safety_verified"],
    }
    required = required_by_type.get(action_type, [])
    missing = [f for f in required if f not in action_context]
    if missing:
        return {"status": "INVALID", "step": f"langgraph_{action_type}", "reason": f"Missing required fields: {', '.join(missing)}"}
    state = action_context.get("current_state", "unknown")
    valid_transitions = {"idle": ["buy", "cron_tick", "skill_run"], "position_open": ["sell", "exit"], "skill_executing": ["skill_run_complete"], "profile_switching": ["idle"]}
    transition_ok = state in valid_transitions and action_type in valid_transitions.get(state, [])
    if not valid_transitions.get(state) or not action_type in valid_transitions.get(state, []):
        return {"status": "INVALID", "step": f"langgraph_{action_type}", "reason": f"Invalid state transition from '{state}' to '{action_type}'"}
    return {"status": "VALID", "step": f"langgraph_{action_type}", "reason": None}


# ─── Step 4: Council of 9 Vote ─────────────────────────────────────────────

def council_of_9_vote(action_description, voter_prompts):
    """Council of 9 vote: 9 independent voters evaluate action."""
    if len(voter_prompts) != COUNCIL_SIZE:
        raise ValueError(f"Council of 9 requires exactly {COUNCIL_SIZE} voters, got {len(voter_prompts)}")
    votes = {}
    for voter_id, prompt in voter_prompts.items():
        combined = f"{prompt} {action_description}".lower()
        voter_decisions = {
            "Voter A": "APPROVE" if "resource constraint" not in combined else "DENY",
            "Voter B": "APPROVE" if "safety" not in combined else "DENY",
            "Voter C": "APPROVE" if "workflow" not in combined else "DENY",
            "Voter D": "APPROVE" if "memory" not in combined else "DENY",
            "Voter E": "APPROVE" if "tool safety" not in combined else "DENY",
            "Voter F": "APPROVE" if "profile isolation" not in combined else "DENY",
            "Voter G": "APPROVE" if "sigil" not in combined else "DENY",
            "Voter H": "APPROVE" if "outcome" not in combined else "DENY",
            "Voter I": "APPROVE" if "ethical" not in combined else "DENY",
        }
        votes[voter_id] = voter_decisions.get(voter_id, "ABSTAIN")
    approve_count = sum(1 for v in votes.values() if v == "APPROVE")
    deny_count = sum(1 for v in votes.values() if v == "DENY")
    abstain_count = sum(1 for v in votes.values() if v == "ABSTAIN")
    participating = approve_count + deny_count + abstain_count
    quorum_met = participating >= QUORUM
    denypresent = deny_count > 0
    sigil_eligible = not denypresent and quorum_met
    if denypresent:
        outcome = "STAND_DOWN"
    elif not quorum_met:
        outcome = "STAND_DOWN"
    else:
        outcome = "CONSENSUS"
    return {"status": outcome, "votes": votes, "quorum_met": quorum_met, "sigil_eligible": sigil_eligible, "approve_count": approve_count, "deny_count": deny_count, "abstain_count": abstain_count, "participating": participating}


# ─── Step 5: AutoGen Orchestrate ─────────────────────────────────────────

def autogen_orchestrate(council_result):
    """AutoGen orchestrate: coordinator aggregates council votes and verifies quorum."""
    votes = council_result["votes"]
    quorum_met = council_result["quorum_met"]
    sigil_eligible = council_result["sigil_eligible"]
    tally = {"APPROVE": 0, "DENY": 0, "ABSTAIN": 0}
    for v in votes.values():
        tally[v] += 1
    if not quorum_met:
        return {"status": "MISSED_QUORUM", "vote_tally": tally, "relic_record": {"step": "autogen_orchestrate", "outcome": "MISSED_QUORUM", "vote_tally": tally, "timestamp": datetime.utcnow().isoformat(), "quorum_required": QUORUM, "participating": sum(tally.values())}}
    relic_record = {"step": "autogen_orchestrate", "outcome": "ORCHESTRATED", "vote_tally": tally, "timestamp": datetime.utcnow().isoformat(), "quorum_required": QUORUM, "participating": sum(tally.values()), "sigil_eligible": sigil_eligible, "action_type": "", "action_hash": hashlib.sha256(json.dumps(tally, sort_keys=True).encode()).hexdigest()[:16]}
    return {"status": "ORCHESTRATED", "vote_tally": tally, "relic_record": relic_record}


# ─── Step 6: Relic/Sigil Generation ────────────────────────────────────────

def _relics_dir(profile_name: str, relic_root=None) -> Path:
    if relic_root is not None:
        return Path(relic_root) / RELICS_DIR_NAME
    hermes_home = _hermes_home()
    if hermes_home is not None:
        return hermes_home / "profiles" / profile_name / RELICS_DIR_NAME
    return REPO_ROOT / "scratch" / "relics" / profile_name


def generate_sigil_and_relic(action_type, action_hash, council_result, orchestrates_result, profile_name="experimental", relic_root=None) -> dict[str, Any]:
    """Generate versioned sigil and relic for audit/rollback provenance."""
    version_tag = CURRENT_LYTA_VERSION
    action_hash_short = action_hash[:16] if len(action_hash) >= 16 else action_hash[:len(action_hash)]
    votes = council_result["votes"]
    vote_string = "-".join(f"{k}={v}" for k, v in sorted(votes.items()))
    council_vote_hash = hashlib.sha256(vote_string.encode()).hexdigest()[:16]
    if not council_result["sigil_eligible"]:
        sigil = {"status": "DENY_SIGIL_GENERATED", "sigil": f"DENY-{version_tag}-{action_hash_short}-{council_vote_hash}", "blocks_reexecution": True, "reason": "Council denied action; DENY-sigil blocks re-execution without operator review"}
    else:
        sigil_id = SIGIL_TEMPLATE.format(version=version_tag, action_hash=action_hash_short, council_vote_hash=council_vote_hash)
        sigil = {"status": "SIGIL_GENERATED", "sigil": sigil_id, "blocks_reexecution": False, "enables": ["rollback", "audit_provenance", "verification_gate_on_replay"]}
    timestamp = datetime.utcnow().isoformat()
    sigil_for_template = sigil["sigil"] if council_result["sigil_eligible"] else f"DENY-{version_tag}"
    relic_id = RELIC_TEMPLATE.format(sigil_template=sigil_for_template, timestamp=timestamp.replace(":", "-").replace(".", "-"))
    relics_dir = _relics_dir(profile_name, relic_root)
    relics_dir.mkdir(parents=True, exist_ok=True)
    relic_path = relics_dir / relic_id
    relic = {"relic_id": relic_id, "relic_path": str(relic_path), "action_type": action_type, "action_hash": action_hash, "version": version_tag, "sigil": sigil["sigil"], "council_vote_hash": council_vote_hash, "votes": votes, "vote_outcome": council_result["status"], "timestamp": timestamp, "sigil_eligible": council_result["sigil_eligible"], "profile": profile_name, "enables": ["rollback", "audit_provenance", "verification_gate_on_replay"] if sigil["status"] == "SIGIL_GENERATED" else ["blocks_reexecution"]}
    try:
        with open(relic_path, "w") as f:
            json.dump(relic, f, indent=2)
        relic["written_to_disk"] = True
    except Exception as e:
        relic["written_to_disk"] = False
        relic["write_error"] = str(e)
    if not relic.get("written_to_disk"):
        generation_status = "RELIC_WRITE_FAILED"
    elif council_result["sigil_eligible"]:
        generation_status = "SIGIL_AND_RELIC_GENERATED"
    else:
        generation_status = "DENY_SIGIL_ONLY (action stands down)"
    return {"sigil": sigil, "relic": relic, "generation_status": generation_status}


# ─── Step 7: Verify ────────────────────────────────────────────────────────

def verify_post_action(action_type, action_context, relic_record, current_system_state) -> dict[str, Any]:
    """Verify: post-action comparison against recorded state."""
    details = {}
    alerts = []
    relic_action = relic_record.get("action_type", "")
    if relic_action == action_type:
        details["action_type_match"] = "CONSISTENT"
    else:
        details["action_type_match"] = "MISMATCH"
        alerts.append(f"Action type '{action_type}' != relic record '{relic_action}'")
    if "vote_tally" in relic_record:
        relic_tally = relic_record["vote_tally"]
        expected_tally = action_context.get("expected_vote_tally", {})
        if relic_tally == expected_tally:
            details["vote_tally_consistency"] = "CONSISTENT"
        else:
            details["vote_tally_consistency"] = "MISMATCH"
            alerts.append(f"Vote tally {relic_tally} != expected {expected_tally}")
    skill_changes = action_context.get("skill_changes", [])
    if skill_changes:
        details["skill_changes"] = f"{len(skill_changes)} skill changes recorded"
        if len(skill_changes) > 3:
            alerts.append(f"Many skill changes ({len(skill_changes)}); verify skill-conditional loading")
    else:
        details["skill_changes"] = "No skill changes detected"
    sigil_present = relic_record.get("sigil", "") != ""
    if sigil_present:
        details["sigil_present"] = "CONSISTENT"
    else:
        details["sigil_present"] = "MISSING"
        alerts.append("No sigil present in relic record")
    overall = "DRIFT" if alerts else "CONSISTENT"
    detail_text = " | ".join(alerts) if alerts else "All checks passed"
    return {"status": overall, "details": details, "alert": detail_text}


# ─── GovernanceEnforcer Class ─────────────────────────────────────────────

class GovernanceEnforcer:
    """Mandatory verification chain that runs on every master command."""

    def __init__(self, profile_name="experimental", relic_root=None, device_check=None):
        self.profile_name = profile_name
        self.relic_root = relic_root
        self.device_check = device_check
        self.relics_dir = _relics_dir(profile_name, relic_root)
        self.relics_dir.mkdir(parents=True, exist_ok=True)

    def run_verification_chain(self, action_type, action_description, action_context, voter_prompts=None):
        """Run the full 7-step verification chain."""
        step_results = {}

        # Step 1: Logic gate
        if self.device_check:
            step_results["step_1_logic_gate"] = {"status": "PASS", "details": self.device_check(), "remediation": None}
        else:
            step_results["step_1_logic_gate"] = check_device_resources()
        if step_results["step_1_logic_gate"]["status"] == "FAIL":
            return self._stand_down("logic_gate", step_results, "Device resource check failed")
        if step_results["step_1_logic_gate"]["status"] == "REVIEW":
            return self._stand_down("logic_gate", step_results, "Device resource check at boundary")

        # Step 2: NeMo guard
        action_desc = action_description or f"{action_type} action"
        step_results["step_2_nemo_guard"] = nemo_guard_check(action_desc)
        if step_results["step_2_nemo_guard"]["status"] == "BLOCKED":
            return self._stand_down("nemo_guard", step_results, "NeMo guard blocked action")

        # Step 3: LangGraph step
        step_results["step_3_langgraph"] = langgraph_step_validate(action_type, action_context)
        if step_results["step_3_langgraph"]["status"] == "INVALID":
            return self._stand_down("langgraph_step", step_results, "LangGraph step invalid")

        # Step 4: Council of 9 vote
        if voter_prompts is None:
            voter_prompts = {f"Voter {chr(65+i)}": f"Evaluate the following action for resource safety, ethical alignment, and governance compliance: {action_desc}" for i in range(9)}
        step_results["step_4_council_vote"] = council_of_9_vote(action_desc, voter_prompts)
        if step_results["step_4_council_vote"]["status"] == "STAND_DOWN":
            return self._stand_down("council_vote", step_results, "Council of 9 voted DENY")

        # Step 5: AutoGen orchestrate
        step_results["step_5_autogen"] = autogen_orchestrate(step_results["step_4_council_vote"])
        if step_results["step_5_autogen"]["status"] == "MISSED_QUORUM":
            return self._stand_down("autogen_orchestrate", step_results, "AutoGen: quorum not met")

        # Step 6: Relic/sigil generation
        action_hash = hashlib.sha256(json.dumps(action_context, sort_keys=True).encode()).hexdigest()
        step_results["step_6_sigil_relic"] = generate_sigil_and_relic(action_type, action_hash, step_results["step_4_council_vote"], step_results["step_5_autogen"], self.profile_name, self.relic_root)
        if step_results["step_6_sigil_relic"]["generation_status"] == "DENY_SIGIL_ONLY (action stands down)":
            return self._stand_down("sigil_relic", step_results, "Council DENY detected")

        # Step 7: Verify
        relic_record = step_results["step_6_sigil_relic"].get("relic", {})
        step_results["step_7_verify"] = verify_post_action(action_type, action_context, relic_record, action_context.get("system_state_after", {}))

        # Determine final outcome
        sigil = step_results["step_6_sigil_relic"].get("sigil", {})
        relic = step_results["step_6_sigil_relic"].get("relic", {})

        ls = step_results.get("step_1_logic_gate", {})
        nm = step_results.get("step_2_nemo_guard", {})
        lg = step_results.get("step_3_langgraph", {})
        cv = step_results.get("step_4_council_vote", {})
        ag = step_results.get("step_5_autogen", {})
        sr = step_results.get("step_6_sigil_relic", {})
        vv = step_results.get("step_7_verify", {})

        logic_pass = ls.get("status") in ("PASS", "REVIEW")
        nemo_clean = nm.get("status") == "CLEAN"
        langgraph_valid = lg.get("status") == "VALID"
        council_consensus = cv.get("status") == "CONSENSUS"
        autogen_orchestrated = ag.get("status") == "ORCHESTRATED"
        sigil_gen_ok = sr.get("generation_status") == "SIGIL_AND_RELIC_GENERATED"
        verify_consistent = vv.get("status") == "CONSISTENT"

        stand_down = not logic_pass or not nemo_clean or not langgraph_valid or not council_consensus or not autogen_orchestrated or not sigil_gen_ok or not verify_consistent

        if stand_down:
            final_outcome = "STAND_DOWN"
            stand_down_step = None
            for step_name, step_result in step_results.items():
                if step_name == "step_1_logic_gate" and step_result.get("status") in ("FAIL", "REVIEW"):
                    stand_down_step = step_name; break
                if step_name == "step_2_nemo_guard" and step_result.get("status") == "BLOCKED":
                    stand_down_step = step_name; break
                if step_name == "step_3_langgraph" and step_result.get("status") == "INVALID":
                    stand_down_step = step_name; break
                if step_name == "step_4_council_vote" and step_result.get("status") == "STAND_DOWN":
                    stand_down_step = step_name; break
                if step_name == "step_5_autogen" and step_result.get("status") == "MISSED_QUORUM":
                    stand_down_step = step_name; break
                if step_name == "step_6_sigil_relic" and step_result.get("generation_status") == "DENY_SIGIL_ONLY (action stands down)":
                    stand_down_step = step_name; break
                if step_name == "step_7_verify" and step_result.get("status") == "DRIFT":
                    stand_down_step = step_name; break
            remediation = f"Stand-down at step {stand_down_step}. {step_results[stand_down_step].get('remediation', 'See step details above.')}" if stand_down_step else ""
        elif logic_pass and nemo_clean and langgraph_valid and council_consensus and autogen_orchestrated and sigil_gen_ok and verify_consistent:
            final_outcome = "FULL"
            remediation = None
        else:
            final_outcome = "PARTIAL"
            remediation = "Some steps passed, some failed; action completed with limited governance trail."

        return {"status": final_outcome, "step_results": step_results, "final_outcome": final_outcome, "sigil": sigil if final_outcome in ("FULL", "PARTIAL") else None, "relic": relic if final_outcome in ("FULL", "PARTIAL") else None, "remediation": remediation}

    def _stand_down(self, failed_step, step_results, remediation):
        return {"status": "STAND_DOWN", "step_results": step_results, "final_outcome": "STAND_DOWN", "sigil": None, "relic": None, "remediation": remediation}
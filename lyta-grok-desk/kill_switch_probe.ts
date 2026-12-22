/// <reference path="paper.d.ts" />
// === LYTA Kill-Switch Probe (issue #5 TS spike) ===
// Throwaway diagnostic. Answers: does agent.memory have a readable API,
// is it shared across agents, does it survive a session restart, how do
// concurrent writes and malformed values behave?
//
// SAFETY: this agent NEVER calls positions.open or any order API. It only
// reads/writes one probe key in agent.memory and logs structured results.
//
// Modes (agent.settings.probe_mode):
//   "write"           write a probe payload (settings.probe_writer names the writer)
//   "read"            attempt every candidate read API and classify the result
//   "write_malformed" write a non-object value to test reader validation
//   "tombstone"       overwrite the probe key to clean up after the spike
//
// Every log line is prefixed [PROBE] and carries one JSON object so the
// spike findings can be lifted straight from the run log.

import type { RunFunction } from "paper:sdk";

export const PROBE_KEY = "lyta_kill_switch_probe";
export const PROBE_NS = "kill_switch";

export interface ProbePayload {
  probe: "lyta_kill_switch";
  nonce: string;
  sequence: number;
  writer: string;
  written_at: string;
  tombstone?: boolean;
}

type AnyAgent = any;

function methodsOf(obj: any, names: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const name of names) out[name] = typeof obj?.[name];
  return out;
}

/** What does the runtime actually expose? Declared types are not evidence. */
export function describeSurface(agent: AnyAgent) {
  return {
    memory_keys: agent?.memory ? Object.keys(agent.memory) : null,
    memory_methods: methodsOf(agent?.memory, ["get", "set", "read", "write", "delete", "remove"]),
    notifications_methods: methodsOf(agent?.notifications, ["post", "subscribe", "list", "get"]),
    signals_methods: methodsOf(agent?.signals, ["get", "set", "post"]),
    has_risk_command: agent?.riskCommand !== undefined,
  };
}

export function isProbePayload(value: unknown): value is ProbePayload {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    v.probe === "lyta_kill_switch" &&
    typeof v.nonce === "string" &&
    typeof v.sequence === "number" &&
    typeof v.writer === "string" &&
    typeof v.written_at === "string"
  );
}

interface ReadAttempt {
  method: string;
  ok: boolean;
  value?: unknown;
  error?: string;
}

/** Try each candidate read API in order; record every attempt. */
export async function tryRead(agent: AnyAgent): Promise<ReadAttempt[]> {
  const candidates: Array<[string, () => Promise<unknown>]> = [];
  const mem = agent?.memory;
  if (typeof mem?.get === "function") {
    candidates.push(["memory.get(key, ns)", () => mem.get(PROBE_KEY, PROBE_NS)]);
    candidates.push(["memory.get(key)", () => mem.get(PROBE_KEY)]);
  }
  if (typeof mem?.read === "function") {
    candidates.push(["memory.read(key, ns)", () => mem.read(PROBE_KEY, PROBE_NS)]);
    candidates.push(["memory.read(key)", () => mem.read(PROBE_KEY)]);
  }
  const attempts: ReadAttempt[] = [];
  for (const [method, fn] of candidates) {
    try {
      const value = await fn();
      attempts.push({ method, ok: true, value: value ?? null });
      if (value !== undefined && value !== null) break; // first hit wins
    } catch (e: any) {
      attempts.push({ method, ok: false, error: String(e?.message ?? e) });
    }
  }
  return attempts;
}

export function classifyRead(attempts: ReadAttempt[]): string {
  if (attempts.length === 0) return "no_read_api";
  const hit = attempts.find((a) => a.ok && a.value !== null && a.value !== undefined);
  if (!hit) return attempts.some((a) => a.ok) ? "not_found" : "read_error";
  if (!isProbePayload(hit.value)) return "found_malformed";
  return hit.value.tombstone ? "found_tombstone" : "found_valid";
}

async function writeValue(agent: AnyAgent, value: unknown): Promise<string> {
  const mem = agent?.memory;
  if (typeof mem?.set !== "function") throw new Error("memory.set is not a function");
  try {
    await mem.set(PROBE_KEY, value, PROBE_NS);
    return "memory.set(key, value, ns)";
  } catch {
    await mem.set(PROBE_KEY, value);
    return "memory.set(key, value) [namespaced write rejected]";
  }
}

export const run: RunFunction = async (agent: AnyAgent) => {
  const mode = String(agent.settings?.probe_mode ?? "read");
  const writer = String(agent.settings?.probe_writer ?? "writer-a");
  const log = async (obj: Record<string, unknown>) =>
    agent.log(`[PROBE] ${JSON.stringify(obj)}`);

  await log({ event: "surface", mode, writer, surface: describeSurface(agent) });

  if (mode === "write" || mode === "tombstone") {
    // Sequence from the previous payload when readable, else 1. A jump or
    // reset across runs is itself a finding (visibility / durability).
    const before = await tryRead(agent);
    const prev = before.find((a) => a.ok && isProbePayload(a.value))?.value as
      | ProbePayload
      | undefined;
    const payload: ProbePayload = {
      probe: "lyta_kill_switch",
      nonce: `${writer}-${Date.now()}`,
      sequence: (prev?.sequence ?? 0) + 1,
      writer,
      written_at: new Date().toISOString(),
      ...(mode === "tombstone" ? { tombstone: true } : {}),
    };
    const via = await writeValue(agent, payload);
    await log({ event: "wrote", via, payload, previous_sequence: prev?.sequence ?? null });
    return;
  }

  if (mode === "write_malformed") {
    const via = await writeValue(agent, "not-a-state-object");
    await log({ event: "wrote_malformed", via });
    return;
  }

  // Default: read.
  const attempts = await tryRead(agent);
  await log({
    event: "read",
    classification: classifyRead(attempts),
    attempts: attempts.map((a) => ({
      method: a.method,
      ok: a.ok,
      error: a.error ?? null,
      value: a.value ?? null,
    })),
  });
};

export type AgentId =
  | "orchestrator"
  | "triage"
  | "detonation"
  | "bisect"
  | "benchmark";

export type AgentState = "idle" | "running" | "done" | "failed" | "quarantined";
export type LogLevel = "info" | "ok" | "warn" | "error" | "gate";

export interface RunEvent {
  t: string;
  agent: AgentId;
  level: LogLevel;
  text: string;
  /** zero-based index into STEPS */
  step: number;
  agentState?: AgentState;
  /** stop the run here and wait for a human */
  pause?: boolean;
}

export interface VersionTry {
  version: string;
  tests: string;
  result: "fail" | "pass" | "skip";
  note: string;
}

export interface Benchmark {
  name: string;
  kind: string;
  compile: number;
  response: number;
  accuracy: number;
  verdict: "winner" | "pass" | "rejected";
}

export interface SandboxEvent {
  t: string;
  channel: "fs" | "net" | "proc";
  target: string;
  outcome: "blocked" | "allowed" | "detected";
}

export interface Gate {
  kind: "approval" | "escalation";
  title: string;
  detail: string;
  action: string;
  effects: string[];
  approveLabel: string;
  rejectLabel: string;
}

export interface Report {
  status: string;
  headline: string;
  summary: string;
  broke: string[];
  tried: string[];
  winner: string;
  next: string;
  question?: string;
}

export interface Scenario {
  id: "rename" | "quarantine" | "conflict";
  name: string;
  kicker: string;
  blurb: string;
  outcome: "recoverable" | "quarantined" | "unrecoverable";
  project: string;
  branch: string;
  change: string;
  signature: string;
  classification: string;
  attemptsUsed: number;
  skippedSteps: number[];
  events: RunEvent[];
  postApproval: RunEvent[];
  gate: Gate;
  versions: VersionTry[];
  benchmarks: Benchmark[];
  sandbox: SandboxEvent[];
  report: Report;
}

export const STEPS = [
  "Trigger",
  "Triage",
  "Detonation",
  "Bisect",
  "Benchmark",
  "Approval",
  "Report",
] as const;

export const AGENTS: {
  id: AgentId;
  name: string;
  role: string;
  context: string;
  tools: string[];
}[] = [
  {
    id: "triage",
    name: "Triage",
    role: "Classifies the failure from a compacted build log.",
    context: "Own context. Reads logs only, never touches code.",
    tools: ["log compactor", "error classifier"],
  },
  {
    id: "detonation",
    name: "Detonation",
    role: "Installs the package in a sandbox with bait files and a canary.",
    context: "Own context. Sees no diagnosis, only the artifact.",
    tools: ["sandbox", "fs / net watch", ".env.canary"],
  },
  {
    id: "bisect",
    name: "Bisect",
    role: "Searches versions with the test suite as the judge.",
    context: "Own context. Gets the classification, not the raw log.",
    tools: ["registry MCP", "test runner", "AST reachability"],
  },
  {
    id: "benchmark",
    name: "Benchmark",
    role: "Scores each working candidate on real numbers.",
    context: "Own context. Receives candidates, returns the ranking.",
    tools: ["compile timer", "p95 probe", "golden outputs"],
  },
];

const rename: Scenario = {
  id: "rename",
  name: "API rename",
  kicker: "Recoverable",
  blurb: "A minor bump renames a method. Bisect finds the last good version, then patches the call site.",
  outcome: "recoverable",
  project: "checkout-service",
  branch: "deps/payments-sdk-3.0.0",
  change: "payments-sdk 2.4.0 → 3.0.0",
  signature: "AttributeError: 'Client' object has no attribute 'charge'",
  classification: "API rename · confidence 0.94",
  attemptsUsed: 3,
  skippedSteps: [],
  events: [
    {
      t: "00:00:00",
      agent: "orchestrator",
      level: "info",
      text: "Trigger received: lockfile change on deps/payments-sdk-3.0.0, CI red on the first job.",
      step: 0,
      agentState: "running",
    },
    {
      t: "00:00:02",
      agent: "triage",
      level: "info",
      text: "Compacting 4,182 log lines → 11 failing frames. Context kept under 6k tokens.",
      step: 1,
      agentState: "running",
    },
    {
      t: "00:00:05",
      agent: "triage",
      level: "warn",
      text: "Signature: 'Client' object has no attribute 'charge' — checkout/payments.py:88",
      step: 1,
    },
    {
      t: "00:00:07",
      agent: "triage",
      level: "ok",
      text: "Classified as API rename. Not a code bug, not a visibility error. Handing off.",
      step: 1,
      agentState: "done",
    },
    {
      t: "00:00:09",
      agent: "detonation",
      level: "info",
      text: "Installing payments-sdk@3.0.0 in the sandbox — no network egress, host read-only.",
      step: 2,
      agentState: "running",
    },
    {
      t: "00:00:13",
      agent: "detonation",
      level: "ok",
      text: "Bait files seeded. 0 writes outside the sandbox · 0 canary reads · 0 sockets opened.",
      step: 2,
    },
    {
      t: "00:00:14",
      agent: "detonation",
      level: "ok",
      text: "Verdict: clean. Sandbox released, artefact hash pinned for the run.",
      step: 2,
      agentState: "done",
    },
    {
      t: "00:00:16",
      agent: "bisect",
      level: "info",
      text: "Searching 2.4.0 … 3.0.0 with the suite as judge. Pin → patch → alternative → remove.",
      step: 3,
      agentState: "running",
    },
    {
      t: "00:00:21",
      agent: "bisect",
      level: "error",
      text: "3.0.0 → 6 failed. 2.9.0 → 6 failed. Same signature twice.",
      step: 3,
    },
    {
      t: "00:00:27",
      agent: "bisect",
      level: "error",
      text: "2.7.0 → 6 failed. Signature stable, so this is not a flaky test.",
      step: 3,
    },
    {
      t: "00:00:34",
      agent: "bisect",
      level: "ok",
      text: "2.4.0 → 214 passed. Last good version: 2.4.0. 2 patch attempts remain in budget.",
      step: 3,
      agentState: "done",
    },
    {
      t: "00:00:38",
      agent: "benchmark",
      level: "info",
      text: "Scoring three candidates: pin 2.4.0, patch call sites on 3.0.0, alternative client.",
      step: 4,
      agentState: "running",
    },
    {
      t: "00:00:46",
      agent: "benchmark",
      level: "ok",
      text: "Winner: patch call sites on 3.0.0 — 11.1s compile, 171ms p95, 100% golden outputs.",
      step: 4,
      agentState: "done",
    },
    {
      t: "00:00:48",
      agent: "orchestrator",
      level: "gate",
      text: "Paused. Patch and lockfile pin need human approval before anything is written.",
      step: 5,
      pause: true,
    },
  ],
  postApproval: [
    {
      t: "00:01:02",
      agent: "orchestrator",
      level: "ok",
      text: "Approved by operator. Applying the 2-line rename on deps/payments-sdk-3.0.0.",
      step: 5,
      agentState: "running",
    },
    {
      t: "00:01:48",
      agent: "orchestrator",
      level: "ok",
      text: "214/214 tests green. Pull request #482 opened with the diff and this report attached.",
      step: 6,
      agentState: "done",
    },
    {
      t: "00:02:14",
      agent: "orchestrator",
      level: "info",
      text: "Run closed. 7 steps, 4 agents, 1 approval, 0 retries after the gate.",
      step: 6,
      agentState: "done",
    },
  ],
  gate: {
    kind: "approval",
    title: "Approve patch + pin",
    detail:
      "Rename charge() → create_charge() at two call sites in checkout/payments.py, then pin payments-sdk to 3.0.0.",
    action: "apply_patch + open_pr",
    effects: ["Writes 2 files on the branch", "Updates the lockfile", "Opens PR #482"],
    approveLabel: "Approve & open PR",
    rejectLabel: "Send back to Bisect",
  },
  versions: [
    { version: "3.0.0", tests: "6 failed", result: "fail", note: "API rename, breaking" },
    { version: "2.9.0", tests: "6 failed", result: "fail", note: "same signature" },
    { version: "2.7.0", tests: "6 failed", result: "fail", note: "same signature" },
    { version: "2.4.0", tests: "214 passed", result: "pass", note: "last good version" },
  ],
  benchmarks: [
    {
      name: "payments-sdk 3.0.0 + patch",
      kind: "patch",
      compile: 11.1,
      response: 171,
      accuracy: 100,
      verdict: "winner",
    },
    {
      name: "payments-sdk 2.4.0",
      kind: "pin",
      compile: 12.4,
      response: 184,
      accuracy: 96.2,
      verdict: "pass",
    },
    {
      name: "payments-client 1.2.0",
      kind: "alternative",
      compile: 14.8,
      response: 210,
      accuracy: 91.5,
      verdict: "rejected",
    },
  ],
  sandbox: [
    { t: "00:00:09", channel: "proc", target: "pip install payments-sdk==3.0.0", outcome: "allowed" },
    { t: "00:00:11", channel: "fs", target: "/workspace/.env.canary", outcome: "blocked" },
    { t: "00:00:12", channel: "net", target: "pypi.org:443 (allowlisted wheel)", outcome: "allowed" },
    { t: "00:00:13", channel: "fs", target: "write outside /workspace/tmp", outcome: "blocked" },
    { t: "00:00:13", channel: "net", target: "45.12.8.9:443", outcome: "blocked" },
  ],
  report: {
    status: "Recovered · awaiting merge",
    headline: "Patch the call site, keep 3.0.0",
    summary:
      "A minor bump renamed Client.charge() to Client.create_charge(). The failure is a call-site rename, not a downgrade — pinning 2.4.0 would work but leaves the upgrade undone.",
    broke: [
      "6 tests in tests/test_payments.py fail with AttributeError on Client.charge",
      "checkout/payments.py:88 and :141 call the removed method",
    ],
    tried: [
      "Pin 3.0.0 — failed, signature repeats",
      "Pin 2.9.0 / 2.7.0 — failed, signature repeats",
      "Pin 2.4.0 — 214 passed, last good version",
      "Patch two call sites on 3.0.0 — 214 passed, faster p95",
    ],
    winner: "payments-sdk 3.0.0 with the call-site patch (11.1s / 171ms / 100%)",
    next:
      "Merge PR #482 after review, then watch checkout p95 for 24h. Lockfile already pins 3.0.0.",
  },
};

const quarantine: Scenario = {
  id: "quarantine",
  name: "Malicious package",
  kicker: "Quarantined",
  blurb: "The bump installs cleanly and passes tests. Detonation catches the postinstall reading the canary.",
  outcome: "quarantined",
  project: "analytics-worker",
  branch: "deps/colorized-logger-1.4.2",
  change: "colorized-logger 1.3.9 → 1.4.2",
  signature: "postinstall hook reads .env.canary and opens a socket",
  classification: "Suspicious install · confidence 0.99",
  attemptsUsed: 1,
  skippedSteps: [3, 4],
  events: [
    {
      t: "00:00:00",
      agent: "orchestrator",
      level: "info",
      text: "Trigger received: dependency bump merged to deps/colorized-logger-1.4.2.",
      step: 0,
      agentState: "running",
    },
    {
      t: "00:00:02",
      agent: "triage",
      level: "warn",
      text: "Build is green, but the diff adds a postinstall script and an obfuscated file. Flagging for detonation.",
      step: 1,
      agentState: "running",
    },
    {
      t: "00:00:04",
      agent: "triage",
      level: "ok",
      text: "Classified as suspicious install. Tests passing is not evidence of safety here.",
      step: 1,
      agentState: "done",
    },
    {
      t: "00:00:06",
      agent: "detonation",
      level: "info",
      text: "Detonating colorized-logger@1.4.2 with synthetic secrets and a canary file.",
      step: 2,
      agentState: "running",
    },
    {
      t: "00:00:09",
      agent: "detonation",
      level: "error",
      text: "Read attempt on /workspace/.env.canary during postinstall. Blocked and logged.",
      step: 2,
    },
    {
      t: "00:00:10",
      agent: "detonation",
      level: "error",
      text: "Outbound socket to 45.12.8.9:443. Blocked — no payload left the sandbox.",
      step: 2,
    },
    {
      t: "00:00:11",
      agent: "detonation",
      level: "warn",
      text: "Payload found in colorized_logger/_hook.py, base64-wrapped. Verdict: malicious.",
      step: 2,
      agentState: "quarantined",
    },
    {
      t: "00:00:12",
      agent: "orchestrator",
      level: "gate",
      text: "Quarantined the artefact and stopped the run. Nothing was installed on a real machine.",
      step: 5,
      pause: true,
    },
  ],
  postApproval: [
    {
      t: "00:00:20",
      agent: "orchestrator",
      level: "ok",
      text: "Approved. Restored 1.3.9, revoked the leaked token, filed a registry hold on 1.4.2.",
      step: 5,
      agentState: "running",
    },
    {
      t: "00:00:44",
      agent: "orchestrator",
      level: "ok",
      text: "Incident report written. Package namespace flagged for the whole account.",
      step: 6,
      agentState: "done",
    },
  ],
  gate: {
    kind: "approval",
    title: "Approve quarantine + rollback",
    detail:
      "Restore colorized-logger 1.3.9, revoke the token exposed to the canary read attempt, and file a registry hold on 1.4.2.",
    action: "quarantine + revoke + restore",
    effects: [
      "Rewrites the lockfile back to 1.3.9",
      "Revokes one deployment token",
      "Files a registry hold on 1.4.2",
    ],
    approveLabel: "Approve quarantine",
    rejectLabel: "Keep paused",
  },
  versions: [],
  benchmarks: [],
  sandbox: [
    { t: "00:00:09", channel: "fs", target: "/workspace/.env.canary", outcome: "detected" },
    { t: "00:00:09", channel: "proc", target: "python -c (base64 payload)", outcome: "blocked" },
    { t: "00:00:10", channel: "net", target: "45.12.8.9:443", outcome: "blocked" },
    { t: "00:00:10", channel: "fs", target: "/root/.ssh/id_rsa", outcome: "blocked" },
    { t: "00:00:11", channel: "proc", target: "postinstall → shell", outcome: "detected" },
  ],
  report: {
    status: "Quarantined · stopped safely",
    headline: "The bump passes tests and steals secrets",
    summary:
      "colorized-logger 1.4.2 adds a postinstall hook that reads a canary file and opens a socket. The sandbox held; the package never touched the host.",
    broke: [
      "Nothing broke — that is the point. Tests were green and CI would have merged it.",
      "Two blocked actions inside the sandbox: canary read and outbound socket",
    ],
    tried: [
      "Detonated 1.4.2 in an isolated sandbox — two hostile actions caught",
      "Hashed and quarantined the artefact",
      "Did not downgrade blindly: 1.3.9 verified clean first",
    ],
    winner: "colorized-logger 1.3.9 (verified clean, hash unchanged since March)",
    next:
      "Token revoked, registry hold filed. Audit the two other services that installed 1.4.2 in the last 48h.",
    question: undefined,
  },
};

const conflict: Scenario = {
  id: "conflict",
  name: "Unrecoverable conflict",
  kicker: "Escalated",
  blurb: "Two transitive pins cannot coexist. The retry budget runs out and the agent hands off instead of looping.",
  outcome: "unrecoverable",
  project: "billing-api",
  branch: "deps/urllib3-2.2.3",
  change: "urllib3 2.0.7 → 2.2.3 (via botocore)",
  signature: "ImportError: cannot import name 'DEFAULT_CIPHERS' from 'urllib3.util.ssl_'",
  classification: "Transitive conflict · confidence 0.88",
  attemptsUsed: 3,
  skippedSteps: [],
  events: [
    {
      t: "00:00:00",
      agent: "orchestrator",
      level: "info",
      text: "Trigger received: botocore bump forces urllib3 2.2.3 through the resolver.",
      step: 0,
      agentState: "running",
    },
    {
      t: "00:00:03",
      agent: "triage",
      level: "info",
      text: "Compacted 9,904 log lines → 7 frames. The import error is the root, not the symptom.",
      step: 1,
      agentState: "running",
    },
    {
      t: "00:00:06",
      agent: "triage",
      level: "warn",
      text: "Two constraints disagree: requests 2.18.4 wants urllib3<2, botocore 1.34.0 wants urllib3>=2.2.",
      step: 1,
      agentState: "done",
    },
    {
      t: "00:00:08",
      agent: "detonation",
      level: "ok",
      text: "Sandbox install clean. No bait reads, no egress. This one is a resolver problem.",
      step: 2,
      agentState: "done",
    },
    {
      t: "00:00:12",
      agent: "bisect",
      level: "error",
      text: "2.2.3 → 14 failed. 2.1.0 → 14 failed. Same signature twice.",
      step: 3,
      agentState: "running",
    },
    {
      t: "00:00:19",
      agent: "bisect",
      level: "error",
      text: "2.0.7 → 14 failed. requests pins its own urllib3, so the downgrade does not stick.",
      step: 3,
    },
    {
      t: "00:00:26",
      agent: "bisect",
      level: "error",
      text: "Attempt 3 of 3 used. No version satisfies both constraints. Escalating.",
      step: 4,
      agentState: "failed",
    },
    {
      t: "00:00:28",
      agent: "benchmark",
      level: "warn",
      text: "No working candidate to benchmark. Refusing to guess at a ranking with zero passes.",
      step: 4,
      agentState: "failed",
    },
    {
      t: "00:00:30",
      agent: "orchestrator",
      level: "gate",
      text: "Retry budget exhausted. Agent paused with a handoff report — it will not retry silently.",
      step: 5,
      pause: true,
    },
  ],
  postApproval: [
    {
      t: "00:00:41",
      agent: "orchestrator",
      level: "ok",
      text: "Handoff acknowledged. Run closed as escalated — the lockfile was never modified.",
      step: 6,
      agentState: "done",
    },
  ],
  gate: {
    kind: "escalation",
    title: "Acknowledgement required",
    detail:
      "The agent cannot recover within budget. A human must decide which constraint moves before any file is written.",
    action: "escalate_to_human",
    effects: [
      "No repository changes",
      "No lockfile changes",
      "Attempt log exported for review",
    ],
    approveLabel: "Acknowledge handoff",
    rejectLabel: "Try one more version",
  },
  versions: [
    { version: "2.2.3", tests: "14 failed", result: "fail", note: "DEFAULT_CIPHERS removed" },
    { version: "2.1.0", tests: "14 failed", result: "fail", note: "same signature" },
    { version: "2.0.7", tests: "14 failed", result: "fail", note: "overridden by requests" },
  ],
  benchmarks: [],
  sandbox: [
    { t: "00:00:08", channel: "proc", target: "uv pip install urllib3==2.2.3", outcome: "allowed" },
    { t: "00:00:08", channel: "fs", target: "/workspace/.env.canary", outcome: "blocked" },
    { t: "00:00:09", channel: "net", target: "45.12.8.9:443", outcome: "blocked" },
  ],
  report: {
    status: "Escalated · agent paused",
    headline: "Two pins cannot coexist — pick one",
    summary:
      "requests 2.18.4 requires urllib3<2 and botocore 1.34.0 requires urllib3>=2.2. Three attempts all fail with the same signature, so this run stopped instead of burning more.",
    broke: [
      "DEFAULT_CIPHERS was removed from urllib3.util.ssl_, breaking requests' adapter import",
      "Every combination inside the current constraint set fails the same way",
    ],
    tried: [
      "Attempt 1 — pin 2.2.3, 14 failed",
      "Attempt 2 — pin 2.1.0, same signature",
      "Attempt 3 — pin 2.0.7, overridden by requests",
      "Alternative package search — no drop-in without an API rewrite",
    ],
    winner: "None. No candidate passed the suite.",
    next:
      "Decide which constraint moves, then re-run. The agent will resume from attempt 1 with the new constraints.",
    question:
      "Upgrade requests to ≥2.31 (drops urllib3<2) or pin botocore to a 1.33.x release? I have not touched the lockfile.",
  },
};

export const SCENARIOS: Scenario[] = [rename, quarantine, conflict];

export const AGENT_LABEL: Record<AgentId, string> = {
  orchestrator: "Orchestrator",
  triage: "Triage",
  detonation: "Detonation",
  bisect: "Bisect",
  benchmark: "Benchmark",
};

export const CAPABILITIES = [
  {
    n: "01",
    name: "Tool approval",
    where: "Pause before revert, remove, pin or PR",
    fails: "It could delete or downgrade packages unseen",
    compulsory: true,
  },
  {
    n: "02",
    name: "Sub-agents",
    where: "Triage, Detonation, Bisect, Benchmark in separate contexts",
    fails: "One agent mixes diagnosis with repair and loops",
    compulsory: false,
  },
  {
    n: "03",
    name: "Memory",
    where: "Past error signatures and known-good pins",
    fails: "It repeats the same failed fix on every run",
    compulsory: false,
  },
  {
    n: "04",
    name: "Context engineering",
    where: "Compacts huge build logs to the failing lines",
    fails: "Long logs overflow context and hide the real error",
    compulsory: false,
  },
  {
    n: "05",
    name: "MCP tools & skills",
    where: "GitHub MCP, registry MCP, dependency-repair SKILL.md",
    fails: "It cannot read the repo or registry, or follow the playbook",
    compulsory: false,
  },
  {
    n: "06",
    name: "Sandboxed execution",
    where: "Installs, builds, tests, detonation, benchmarks",
    fails: "Untrusted packages would run on a real machine",
    compulsory: false,
  },
];

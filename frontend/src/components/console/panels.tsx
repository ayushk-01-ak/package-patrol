"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Crown,
  FileCode2,
  Globe,
  Network,
  PackageCheck,
  Server,
  ShieldAlert,
  ShieldCheck,
  Timer,
  X,
} from "lucide-react";

import { Chip, Eyebrow, Panel, StatusDot } from "@/components/ui/kit";
import { ThemeToggle } from "@/components/ui/theme";
import {
  AGENTS,
  type AgentId,
  type AgentState,
  type Scenario,
} from "@/lib/scenarios";
import { cn } from "@/lib/utils";

export type Phase = "idle" | "running" | "awaiting" | "rejected" | "done";

const stateTone: Record<AgentState, "ok" | "warn" | "bad" | "brand" | "idle"> = {
  idle: "idle",
  running: "brand",
  done: "ok",
  failed: "bad",
  quarantined: "warn",
};

const stateChip: Record<AgentState, "neutral" | "ok" | "warn" | "bad" | "brand"> = {
  idle: "neutral",
  running: "brand",
  done: "ok",
  failed: "bad",
  quarantined: "warn",
};

const stateLabel: Record<AgentState, string> = {
  idle: "idle",
  running: "working",
  done: "done",
  failed: "halted",
  quarantined: "quarantined",
};

export function SettingsPanel() {
  const [backendStatus, setBackendStatus] = useState<"checking" | "connected" | "unavailable">(
    "checking",
  );
  const [backendError, setBackendError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    fetch("/api/v1/health", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Backend returned HTTP ${response.status}`);
        }
        setBackendStatus("connected");
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setBackendStatus("unavailable");
        setBackendError(error instanceof Error ? error.message : "Health check failed");
      });

    return () => controller.abort();
  }, []);

  const backendTone =
    backendStatus === "connected" ? "ok" : backendStatus === "unavailable" ? "bad" : "neutral";

  return (
    <div className="space-y-4">
      <Panel className="overflow-hidden">
        <PanelHeader
          eyebrow="settings"
          title="Workspace"
          right={<Chip>saved on this device</Chip>}
        />
        <div className="divide-y divide-line">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
            <div className="max-w-[52ch]">
              <p className="text-[13px]">Theme</p>
              <p className="mt-1 text-[11.5px] leading-relaxed text-faint">
                White switches the whole app — landing page, console and charts — to a
                light surface with the same ember accent.
              </p>
            </div>
            <ThemeToggle />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
            <div className="max-w-[52ch]">
              <p className="text-[13px]">Backend API</p>
              <p className="mt-1 text-[11.5px] leading-relaxed text-faint">
                Checks connectivity through the frontend API proxy.
              </p>
              {backendError && (
                <p role="status" className="mt-1 text-[11px] text-bad/90">
                  {backendError}
                </p>
              )}
            </div>
            <Chip tone={backendTone}>
              {backendStatus === "checking"
                ? "checking"
                : backendStatus === "connected"
                  ? "connected"
                  : "unavailable"}
            </Chip>
          </div>
        </div>
      </Panel>

      <Panel className="px-5 py-4">
        <Eyebrow>preferences</Eyebrow>
        <p className="mt-2 max-w-[70ch] text-[11.5px] leading-relaxed text-faint">
          The theme choice is stored in this browser only. The console walkthrough,
          runs, approvals and traces are demo data and are not written to an account.
        </p>
      </Panel>
    </div>
  );
}
export function PanelHeader({
  title,
  eyebrow,
  right,
}: {
  title: string;
  eyebrow: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
      <div>
        <Eyebrow>{eyebrow}</Eyebrow>
        <h2 className="mt-1 text-[15px] font-medium tracking-[-0.01em]">{title}</h2>
      </div>
      {right}
    </div>
  );
}

export function AgentsPanel({
  scenario,
  agentStates,
  visible,
}: {
  scenario: Scenario;
  agentStates: Record<AgentId, AgentState>;
  visible: { agent: AgentId; text: string }[];
}) {
  return (
    <div className="space-y-4">
      <Panel className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div className="flex items-center gap-3">
          <span className="grid size-9 place-items-center rounded-lg border border-brand/25 bg-brand/10 text-brand">
            <Network className="size-4" />
          </span>
          <div>
            <p className="text-[14px] font-medium">Orchestrator</p>
            <p className="font-mono text-[10px] text-faint">
              run control · retry budget · approval gate
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Chip tone="neutral">7 steps</Chip>
          <Chip tone="neutral">4 sub-agents</Chip>
          <Chip tone={agentStates.orchestrator === "done" ? "ok" : "brand"}>
            <StatusDot
              tone={stateTone[agentStates.orchestrator]}
              pulse={agentStates.orchestrator === "running"}
            />
            {stateLabel[agentStates.orchestrator]}
          </Chip>
        </div>
      </Panel>

      <div className="grid gap-3 md:grid-cols-2">
        {AGENTS.map((agent, index) => {
          const state = agentStates[agent.id];
          const last = [...visible].reverse().find((event) => event.agent === agent.id);
          return (
            <Panel key={agent.id} sheen className="flex flex-col p-5">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-[10px] text-brand/70">
                    0{index + 1}
                  </span>
                  <h3 className="text-[15px] font-medium">{agent.name}</h3>
                </div>
                <Chip tone={stateChip[state]}>
                  <StatusDot tone={stateTone[state]} pulse={state === "running"} />
                  {stateLabel[state]}
                </Chip>
              </div>
              <p className="mt-3 text-[13px] leading-relaxed text-muted">{agent.role}</p>
              <div className="mt-4 rounded-lg border border-line bg-canvas/60 px-3 py-2">
                <p className="font-mono text-[9px] tracking-[0.1em] text-faint uppercase">
                  context
                </p>
                <p className="mt-1 text-[11.5px] leading-relaxed text-ink/65">{agent.context}</p>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {agent.tools.map((tool) => (
                  <span
                    key={tool}
                    className="rounded border border-line px-1.5 py-0.5 font-mono text-[9px] text-faint"
                  >
                    {tool}
                  </span>
                ))}
              </div>
              <div className="mt-auto flex items-start gap-2 border-t border-line pt-3">
                <span className="mt-1 font-mono text-[9px] tracking-[0.1em] text-faint uppercase">
                  last
                </span>
                <p className="line-clamp-2 font-mono text-[10.5px] leading-relaxed text-muted">
                  {last ? last.text : "waiting for handoff"}
                </p>
              </div>
            </Panel>
          );
        })}
      </div>

      <Panel className="px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Timer className="size-3.5 text-faint" />
            <span className="font-mono text-[10px] tracking-[0.08em] text-faint uppercase">
              escalation rule
            </span>
          </div>
          <p className="text-[12px] text-muted">
            Stop after <span className="text-ink">3 failed attempts</span> or when the same
            signature repeats twice. Run: <span className="text-ink">{scenario.attemptsUsed}</span>{" "}
            attempts used.
          </p>
        </div>
      </Panel>
    </div>
  );
}

const channelIcon = {
  fs: FileCode2,
  net: Globe,
  proc: Server,
};

export function SandboxPanel({ scenario }: { scenario: Scenario }) {
  const hostile = scenario.outcome === "quarantined";

  return (
    <div className="space-y-4">
      <Panel
        className={cn(
          "flex flex-wrap items-center justify-between gap-4 px-5 py-4",
          hostile ? "border-bad/25 bg-bad/[0.04]" : "border-ok/25 bg-ok/[0.03]",
        )}
      >
        <div className="flex items-center gap-3">
          <span
            className={cn(
              "grid size-9 place-items-center rounded-lg border",
              hostile
                ? "border-bad/30 bg-bad/10 text-bad"
                : "border-ok/30 bg-ok/10 text-ok",
            )}
          >
            {hostile ? <ShieldAlert className="size-4" /> : <ShieldCheck className="size-4" />}
          </span>
          <div>
            <p className="text-[14px] font-medium">
              {hostile ? "Malicious artefact quarantined" : "Sandbox released clean"}
            </p>
            <p className="font-mono text-[10px] text-faint">
              {scenario.project} · no host writes · egress allowlisted
            </p>
          </div>
        </div>
        <Chip tone={hostile ? "bad" : "ok"}>{hostile ? "quarantine" : "no canary reads"}</Chip>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <Panel>
          <PanelHeader
            eyebrow="detonation"
            title="Watched syscalls"
            right={<Chip>{scenario.sandbox.length} events</Chip>}
          />
          <div className="divide-y divide-line">
            {scenario.sandbox.map((event, index) => {
              const Icon = channelIcon[event.channel];
              return (
                <div
                  key={`${event.target}-${index}`}
                  className="flex items-center gap-3 px-5 py-3 font-mono text-[11px]"
                >
                  <span className="text-faint">{event.t}</span>
                  <Icon className="size-3.5 text-faint" />
                  <span className="flex-1 truncate text-muted">{event.target}</span>
                  <span
                    className={cn(
                      "shrink-0 text-[10px] uppercase",
                      event.outcome === "allowed" && "text-ok/80",
                      event.outcome === "blocked" && "text-faint",
                      event.outcome === "detected" && "text-bad",
                    )}
                  >
                    {event.outcome}
                  </span>
                </div>
              );
            })}
          </div>
        </Panel>

        <div className="space-y-4">
          <Panel className="p-5">
            <Eyebrow>canary</Eyebrow>
            <div className="mt-3 flex items-center justify-between rounded-lg border border-line bg-canvas/60 px-3 py-3 font-mono text-[11px]">
              <span className="text-muted">.env.canary</span>
              <span className={hostile ? "text-bad" : "text-ok"}>
                {hostile ? "read attempt blocked" : "untouched"}
              </span>
            </div>
            <p className="mt-3 text-[11.5px] leading-relaxed text-faint">
              Bait values are synthetic. A read attempt is evidence of intent, not a
              false positive from a build step.
            </p>
          </Panel>

          <Panel className="p-5">
            <Eyebrow>policy</Eyebrow>
            <ul className="mt-3 space-y-2 text-[12px] text-muted">
              {[
                "Read-only host mount",
                "Egress allowlist: package registry only",
                "Postinstall hooks sandboxed",
                "Artefact hashed before quarantine",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 size-3 shrink-0 text-ok/70" />
                  {item}
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}

export function VersionsPanel({ scenario }: { scenario: Scenario }) {
  const skipped = scenario.skippedSteps.includes(3);

  return (
    <div className="space-y-4">
      <Panel className="px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Eyebrow>bisect search</Eyebrow>
            <p className="mt-1 text-[13px] text-muted">
              Order of attempts: <span className="text-ink">pin</span> →{" "}
              <span className="text-ink">patch</span> →{" "}
              <span className="text-ink">alternative</span> →{" "}
              <span className="text-ink">remove</span>
            </p>
          </div>
          <Chip tone="brand">{scenario.attemptsUsed} / 3 attempts</Chip>
        </div>
      </Panel>

      {skipped ? (
        <EmptyState
          icon={<ShieldAlert className="size-5" />}
          title="Bisect never ran"
          body="Detonation stopped the run before any version was installed. Searching versions would not make a malicious package safe."
        />
      ) : (
        <Panel>
          <PanelHeader
            eyebrow="versions"
            title={`${scenario.change}`}
            right={<Chip>{scenario.versions.length} tried</Chip>}
          />
          <div className="divide-y divide-line">
            {scenario.versions.map((version) => (
              <div
                key={version.version}
                className="grid grid-cols-[80px_1fr_auto] items-center gap-3 px-5 py-3.5"
              >
                <span className="font-mono text-[12px] text-ink">{version.version}</span>
                <div>
                  <p className="text-[12px] text-muted">{version.tests}</p>
                  <p className="font-mono text-[10px] text-faint">{version.note}</p>
                </div>
                <span
                  className={cn(
                    "flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[9.5px] uppercase",
                    version.result === "pass"
                      ? "border-ok/25 bg-ok/10 text-ok"
                      : "border-bad/25 bg-bad/10 text-bad",
                  )}
                >
                  {version.result === "pass" ? (
                    <Check className="size-3" />
                  ) : (
                    <X className="size-3" />
                  )}
                  {version.result}
                </span>
              </div>
            ))}
          </div>
          <div className="border-t border-line px-5 py-3 font-mono text-[10px] text-faint">
            last good version is the floor for the patch attempt — not the fix by itself
          </div>
        </Panel>
      )}
    </div>
  );
}

export function BenchmarksPanel({ scenario }: { scenario: Scenario }) {
  if (scenario.benchmarks.length === 0) {
    return (
      <EmptyState
        icon={<AlertTriangle className="size-5" />}
        title="No candidate reached the benchmark"
        body="The agent refuses to rank options that have zero passing tests. Escalation happened instead of a fabricated comparison."
      />
    );
  }

  const maxCompile = Math.max(...scenario.benchmarks.map((b) => b.compile));
  const maxResponse = Math.max(...scenario.benchmarks.map((b) => b.response));

  return (
    <div className="space-y-4">
      <Panel className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
        <div>
          <Eyebrow>benchmark</Eyebrow>
          <p className="mt-1 text-[13px] text-muted">
            Real numbers per candidate: compile time, response time, output accuracy.
          </p>
        </div>
        <Chip tone="brand">winner: patch 3.0.0</Chip>
      </Panel>

      <Panel>
        <div className="grid grid-cols-[1.4fr_0.7fr_0.7fr_0.7fr_auto] gap-3 border-b border-line px-5 py-3 font-mono text-[9.5px] tracking-[0.1em] text-faint uppercase">
          <span>candidate</span>
          <span className="text-right">compile</span>
          <span className="text-right">p95</span>
          <span className="text-right">accuracy</span>
          <span className="w-14 text-right">verdict</span>
        </div>
        <div className="divide-y divide-line">
          {scenario.benchmarks.map((benchmark) => (
            <div
              key={benchmark.name}
              className={cn(
                "grid grid-cols-[1.4fr_0.7fr_0.7fr_0.7fr_auto] items-center gap-3 px-5 py-4",
                benchmark.verdict === "winner" && "bg-brand/[0.045]",
              )}
            >
              <div className="min-w-0">
                <p className="truncate text-[12.5px] text-ink">{benchmark.name}</p>
                <div className="mt-1 flex items-center gap-2">
                  <span className="font-mono text-[9.5px] text-faint uppercase">
                    {benchmark.kind}
                  </span>
                  {benchmark.verdict === "winner" && (
                    <Crown className="size-3 text-brand" />
                  )}
                </div>
              </div>
              <div className="text-right">
                <p className="font-mono text-[11.5px] text-muted">{benchmark.compile.toFixed(1)}s</p>
                <div className="mt-1 ml-auto h-1 w-full max-w-16 overflow-hidden rounded-full bg-tint">
                  <div
                    className="h-full rounded-full bg-brand/60"
                    style={{ width: `${(benchmark.compile / maxCompile) * 100}%` }}
                  />
                </div>
              </div>
              <div className="text-right">
                <p className="font-mono text-[11.5px] text-muted">{benchmark.response}ms</p>
                <div className="mt-1 ml-auto h-1 w-full max-w-16 overflow-hidden rounded-full bg-tint">
                  <div
                    className="h-full rounded-full bg-brand/40"
                    style={{ width: `${(benchmark.response / maxResponse) * 100}%` }}
                  />
                </div>
              </div>
              <div className="text-right">
                <p className="font-mono text-[11.5px] text-muted">
                  {benchmark.accuracy.toFixed(1)}%
                </p>
                <div className="mt-1 ml-auto h-1 w-full max-w-16 overflow-hidden rounded-full bg-tint">
                  <div
                    className="h-full rounded-full bg-ok/50"
                    style={{ width: `${benchmark.accuracy}%` }}
                  />
                </div>
              </div>
              <div className="w-14 text-right">
                <Chip
                  tone={
                    benchmark.verdict === "winner"
                      ? "brand"
                      : benchmark.verdict === "pass"
                        ? "neutral"
                        : "bad"
                  }
                >
                  {benchmark.verdict}
                </Chip>
              </div>
            </div>
          ))}
        </div>
        <div className="border-t border-line px-5 py-3 font-mono text-[10px] text-faint">
          accuracy = suite + golden outputs captured from 2.4.0
        </div>
      </Panel>
    </div>
  );
}

export function ReportPanel({
  scenario,
  phase,
  approved,
}: {
  scenario: Scenario;
  phase: Phase;
  approved: boolean;
}) {
  const resolved = phase === "done";
  const report = scenario.report;

  return (
    <div className="space-y-4">
      <Panel sheen className="p-5 sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Eyebrow>handoff report</Eyebrow>
          <div className="flex items-center gap-2">
            <Chip tone={resolved ? "ok" : phase === "awaiting" ? "warn" : "brand"}>
              {report.status}
            </Chip>
            <Chip>{scenario.attemptsUsed} attempts</Chip>
          </div>
        </div>

        <h2 className="mt-5 max-w-[30ch] text-[clamp(24px,3vw,34px)] leading-[1.08] font-medium tracking-[-0.035em]">
          {report.headline}
        </h2>
        <p className="mt-4 max-w-[70ch] text-[14px] leading-relaxed text-muted">
          {report.summary}
        </p>

        <div className="mt-7 grid gap-6 md:grid-cols-2">
          <div>
            <p className="font-mono text-[9.5px] tracking-[0.12em] text-faint uppercase">
              what broke
            </p>
            <ul className="mt-2.5 space-y-2">
              {report.broke.map((item) => (
                <li key={item} className="flex items-start gap-2 text-[12.5px] leading-relaxed text-ink/80">
                  <X className="mt-0.5 size-3 shrink-0 text-bad/70" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="font-mono text-[9.5px] tracking-[0.12em] text-faint uppercase">
              what was tried
            </p>
            <ul className="mt-2.5 space-y-2">
              {report.tried.map((item) => (
                <li key={item} className="flex items-start gap-2 text-[12.5px] leading-relaxed text-ink/80">
                  <PackageCheck className="mt-0.5 size-3 shrink-0 text-faint" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>

        {report.question && (
          <div className="mt-6 rounded-xl border border-brand/25 bg-brand/[0.06] p-4">
            <p className="font-mono text-[9.5px] tracking-[0.12em] text-brand/80 uppercase">
              the exact question
            </p>
            <p className="mt-2 text-[13px] leading-relaxed text-ink/90">{report.question}</p>
          </div>
        )}

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-line bg-canvas-2/80 p-4">
            <p className="font-mono text-[9.5px] tracking-[0.12em] text-faint uppercase">
              winner
            </p>
            <p className="mt-1.5 text-[13px] leading-relaxed text-ink/85">{report.winner}</p>
          </div>
          <div className="rounded-xl border border-line bg-canvas-2/80 p-4">
            <p className="font-mono text-[9.5px] tracking-[0.12em] text-faint uppercase">
              next action
            </p>
            <p className="mt-1.5 text-[13px] leading-relaxed text-ink/85">{report.next}</p>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 font-mono text-[10px] text-faint">
          <span className="flex items-center gap-1.5">
            <Timer className="size-3" /> read time 1m 42s
          </span>
          <span>
            {approved
              ? "approved by human · changes applied"
              : phase === "awaiting"
                ? "paused · awaits a human decision"
                : phase === "rejected"
                  ? "returned to bisect by human"
                  : "live run"}
          </span>
        </div>
      </Panel>

      <div className="grid gap-3 md:grid-cols-3">
        {[
          { label: "Project", value: scenario.project },
          { label: "Branch", value: scenario.branch },
          { label: "Signature", value: scenario.signature },
        ].map((item) => (
          <Panel key={item.label} className="px-4 py-3">
            <p className="font-mono text-[9px] tracking-[0.12em] text-faint uppercase">
              {item.label}
            </p>
            <p className="mt-1 truncate font-mono text-[11px] text-muted">{item.value}</p>
          </Panel>
        ))}
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  body,
}: {
  icon: React.ReactNode;
  title: string;
  body: string;
}) {
  return (
    <Panel className="flex flex-col items-center justify-center px-6 py-16 text-center">
      <span className="mb-4 grid size-11 place-items-center rounded-xl border border-line bg-canvas-2 text-faint">
        {icon}
      </span>
      <h3 className="text-[16px] font-medium">{title}</h3>
      <p className="mt-2 max-w-[52ch] text-[13px] leading-relaxed text-muted">{body}</p>
    </Panel>
  );
}

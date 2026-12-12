"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  BarChart3,
  Bot,
  Check,
  FileText,
  GitBranch,
  LayoutDashboard,
  Lock,
  RotateCcw,
  Settings,
  Shield,
  X,
} from "lucide-react";

import {
  AgentsPanel,
  BenchmarksPanel,
  PanelHeader,
  ReportPanel,
  SandboxPanel,
  SettingsPanel,
  VersionsPanel,
  type Phase,
} from "@/components/console/panels";
import { Chip, Eyebrow, Panel, StatusDot, Wordmark } from "@/components/ui/kit";
import {
  AGENTS,
  AGENT_LABEL,
  SCENARIOS,
  STEPS,
  type AgentId,
  type AgentState,
  type LogLevel,
  type Scenario,
} from "@/lib/scenarios";
import { cn } from "@/lib/utils";

type PanelId =
  | "overview"
  | "agents"
  | "sandbox"
  | "versions"
  | "benchmarks"
  | "report"
  | "settings";

const NAV: { id: PanelId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "agents", label: "Agents", icon: Bot },
  { id: "sandbox", label: "Sandbox", icon: Shield },
  { id: "versions", label: "Versions", icon: GitBranch },
  { id: "benchmarks", label: "Benchmarks", icon: BarChart3 },
  { id: "report", label: "Report", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

const levelText: Record<LogLevel, string> = {
  info: "text-muted",
  ok: "text-ink/85",
  warn: "text-warn/90",
  error: "text-bad/90",
  gate: "text-brand",
};

const agentColor: Record<AgentId, string> = {
  orchestrator: "text-brand/80",
  triage: "text-a-triage",
  detonation: "text-a-detonation",
  bisect: "text-a-bisect",
  benchmark: "text-a-benchmark",
};

const phaseChip: Record<Phase, { tone: "brand" | "ok" | "warn" | "bad" | "neutral"; label: string }> = {
  idle: { tone: "neutral", label: "idle" },
  running: { tone: "brand", label: "running" },
  awaiting: { tone: "warn", label: "awaiting human" },
  rejected: { tone: "bad", label: "returned" },
  done: { tone: "ok", label: "closed" },
};

export function ConsoleApp() {
  const [scenarioId, setScenarioId] = useState<Scenario["id"]>("rename");
  const [panel, setPanel] = useState<PanelId>("overview");
  const [revealed, setRevealed] = useState(0);
  const [approved, setApproved] = useState(false);
  const [phase, setPhase] = useState<Phase>("running");

  const scenario = useMemo(
    () => SCENARIOS.find((item) => item.id === scenarioId) ?? SCENARIOS[0],
    [scenarioId],
  );

  const reset = useCallback((id: Scenario["id"]) => {
    setScenarioId(id);
    setRevealed(0);
    setApproved(false);
    setPhase("running");
    setPanel("overview");
  }, []);

  const allEvents = useMemo(
    () => (approved ? [...scenario.events, ...scenario.postApproval] : scenario.events),
    [scenario, approved],
  );

  useEffect(() => {
    if (phase !== "running") return;
    if (revealed >= allEvents.length) {
      setPhase("done");
      return;
    }
    const next = allEvents[revealed];
    const delay = revealed === 0 ? 650 : 950;
    const timer = setTimeout(() => {
      setRevealed((count) => count + 1);
      if (next.pause) setPhase("awaiting");
    }, delay);
    return () => clearTimeout(timer);
  }, [phase, revealed, allEvents]);

  const visible = allEvents.slice(0, revealed);
  const currentStep = visible.length > 0 ? visible[visible.length - 1].step : 0;

  const agentStates = useMemo(() => {
    const states: Record<AgentId, AgentState> = {
      orchestrator: "idle",
      triage: "idle",
      detonation: "idle",
      bisect: "idle",
      benchmark: "idle",
    };
    if (phase !== "idle") states.orchestrator = "running";
    for (const event of visible) {
      states[event.agent] = event.agentState ?? "running";
    }
    if (phase === "awaiting") states.orchestrator = "running";
    return states;
  }, [visible, phase]);

  const approve = () => {
    setApproved(true);
    setPhase("running");
  };

  const reject = () => {
    setPhase("rejected");
  };

  const logRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = logRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [revealed]);

  return (
    <div className="min-h-dvh bg-canvas-2">
      <div className="flex">
        <aside className="sticky top-0 hidden h-dvh w-[230px] shrink-0 flex-col border-r border-line bg-canvas lg:flex">
          <div className="flex h-16 items-center border-b border-line px-5">
            <Wordmark />
          </div>

          <nav className="flex-1 space-y-0.5 p-3">
            <p className="px-2 pt-3 pb-2 font-mono text-[9px] tracking-[0.16em] text-faint uppercase">
              run #482
            </p>
            {NAV.map((item) => {
              const active = panel === item.id;
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setPanel(item.id)}
                  className={cn(
                    "group flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[13px] transition-colors",
                    active
                      ? "bg-brand/10 text-ink"
                      : "text-muted hover:bg-tint hover:text-ink",
                  )}
                >
                  <Icon
                    className={cn(
                      "size-4 shrink-0",
                      active ? "text-brand" : "text-faint group-hover:text-muted",
                    )}
                  />
                  {item.label}
                  {item.id === "report" && phase === "awaiting" && (
                    <span className="ml-auto size-1.5 rounded-full bg-brand" />
                  )}
                </button>
              );
            })}

            <div className="mt-6 border-t border-line pt-4">
              <p className="px-2 font-mono text-[9px] tracking-[0.16em] text-faint uppercase">
                retry budget
              </p>
              <div className="mt-2 flex items-center gap-1.5 px-2">
                {[0, 1, 2].map((index) => (
                  <span
                    key={index}
                    className={cn(
                      "h-1 flex-1 rounded-full",
                      index < scenario.attemptsUsed ? "bg-brand/70" : "bg-tint-2",
                    )}
                  />
                ))}
              </div>
              <p className="mt-2 px-2 font-mono text-[10px] text-faint">
                {scenario.attemptsUsed} of 3 used
              </p>
            </div>
          </nav>

          <div className="space-y-2 border-t border-line p-3">
            <button
              type="button"
              onClick={() => reset(scenario.id)}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-line-2 px-3 py-2 text-[12px] text-muted transition-colors hover:border-brand/30 hover:text-ink"
            >
              <RotateCcw className="size-3.5" />
              Replay this run
            </button>
            <Link
              href="/"
              className="flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-[12px] text-faint transition-colors hover:text-muted"
            >
              <ArrowLeft className="size-3.5" />
              Back to site
            </Link>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-30 border-b border-line bg-canvas/85 backdrop-blur-xl">
            <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
              <div className="flex min-w-0 items-center gap-3">
                <div className="lg:hidden">
                  <Wordmark compact />
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 font-mono text-[10px] text-faint">
                    <span>console</span>
                    <span>/</span>
                    <span className="text-muted">run #482</span>
                    <span className="hidden sm:inline">·</span>
                    <span className="hidden truncate sm:inline">{scenario.branch}</span>
                  </div>
                  <p className="mt-0.5 truncate text-[14px] font-medium">{scenario.project}</p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <Chip tone={phaseChip[phase].tone}>
                  <StatusDot
                    tone={
                      phaseChip[phase].tone === "neutral" ? "idle" : phaseChip[phase].tone
                    }
                    pulse={phase === "running"}
                  />
                  {phaseChip[phase].label}
                </Chip>
                <button
                  type="button"
                  onClick={() => reset(scenario.id)}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line-2 px-2.5 font-mono text-[10px] tracking-[0.06em] text-muted uppercase transition-colors hover:text-ink"
                >
                  <RotateCcw className="size-3" />
                  Replay
                </button>
              </div>
            </div>

            <div className="flex gap-2 overflow-x-auto border-t border-line px-4 py-2.5 sm:px-6">
              {SCENARIOS.map((item) => {
                const active = item.id === scenarioId;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => reset(item.id)}
                    className={cn(
                      "group flex shrink-0 items-center gap-2 rounded-lg border px-3 py-1.5 text-left transition-colors",
                      active
                        ? "border-brand/35 bg-brand/[0.08]"
                        : "border-line bg-panel/40 hover:border-line-2",
                    )}
                  >
                    <span
                      className={cn(
                        "size-1.5 rounded-full",
                        item.outcome === "recoverable" && "bg-ok",
                        item.outcome === "quarantined" && "bg-warn",
                        item.outcome === "unrecoverable" && "bg-bad",
                      )}
                    />
                    <span className="text-[12px] whitespace-nowrap">{item.name}</span>
                    <span className="font-mono text-[9px] tracking-[0.08em] text-faint uppercase">
                      {item.kicker}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="flex gap-1 overflow-x-auto border-t border-line px-3 py-2 lg:hidden">
              {NAV.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setPanel(item.id)}
                  className={cn(
                    "shrink-0 rounded-md px-2.5 py-1.5 font-mono text-[10px] tracking-[0.06em] uppercase transition-colors",
                    panel === item.id ? "bg-brand/10 text-brand" : "text-faint",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </header>

          <main className="mx-auto max-w-[1320px] px-4 py-5 sm:px-6 lg:py-6">
            {panel === "overview" && (
              <Overview
                scenario={scenario}
                phase={phase}
                visible={visible}
                approved={approved}
                currentStep={currentStep}
                agentStates={agentStates}
                logRef={logRef}
                onApprove={approve}
                onReject={reject}
                onOpenReport={() => setPanel("report")}
              />
            )}
            {panel === "agents" && (
              <AgentsPanel scenario={scenario} agentStates={agentStates} visible={visible} />
            )}
            {panel === "sandbox" && <SandboxPanel scenario={scenario} />}
            {panel === "versions" && <VersionsPanel scenario={scenario} />}
            {panel === "benchmarks" && <BenchmarksPanel scenario={scenario} />}
            {panel === "report" && (
              <ReportPanel scenario={scenario} phase={phase} approved={approved} />
            )}
            {panel === "settings" && <SettingsPanel />}
          </main>
        </div>
      </div>
    </div>
  );
}
function Overview({
  scenario,
  phase,
  visible,
  approved,
  currentStep,
  agentStates,
  logRef,
  onApprove,
  onReject,
  onOpenReport,
}: {
  scenario: Scenario;
  phase: Phase;
  visible: { t: string; agent: AgentId; level: LogLevel; text: string; step: number }[];
  approved: boolean;
  currentStep: number;
  agentStates: Record<AgentId, AgentState>;
  logRef: React.RefObject<HTMLDivElement | null>;
  onApprove: () => void;
  onReject: () => void;
  onOpenReport: () => void;
}) {
  return (
    <div className="space-y-4">
      <Panel sheen className="grid gap-4 px-5 py-4 md:grid-cols-[1.1fr_1fr_auto] md:items-center">
        <div>
          <Eyebrow>change under test</Eyebrow>
          <p className="mt-1.5 font-mono text-[13px] text-ink">{scenario.change}</p>
          <p className="mt-1 font-mono text-[10px] text-faint">{scenario.branch}</p>
        </div>
        <div className="min-w-0">
          <Eyebrow>failure signature</Eyebrow>
          <p className="mt-1.5 whitespace-normal break-words font-mono text-[11px] text-bad/85" title={scenario.signature}>
            {scenario.signature}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 md:justify-end">
          <Chip tone="brand">{scenario.classification}</Chip>
        </div>
      </Panel>

      <StepRail current={currentStep} skipped={scenario.skippedSteps} phase={phase} />

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <Panel className="flex min-h-[420px] flex-col overflow-hidden">
          <PanelHeader
            eyebrow="live trace"
            title="Agent output"
            right={
              <Chip tone={phase === "running" ? "brand" : "neutral"}>
                <StatusDot tone={phase === "running" ? "brand" : "idle"} pulse={phase === "running"} />
                {phase === "running" ? "streaming" : "paused"}
              </Chip>
            }
          />
          <div
            ref={logRef}
            className="h-[440px] overflow-y-auto p-3 font-mono text-[11px] leading-relaxed"
          >
            {visible.map((event, index) => (
              <div
                key={`${event.t}-${index}`}
                className={cn(
                  "grid grid-cols-[48px_74px_1fr] gap-2 rounded px-2 py-1.5",
                  event.level === "gate" && "border-l-2 border-brand bg-brand/[0.06]",
                  event.level === "error" && "bg-bad/[0.035]",
                )}
              >
                <span className="text-faint">{event.t}</span>
                <span className={cn("truncate", agentColor[event.agent])}>
                  {AGENT_LABEL[event.agent].toLowerCase()}
                </span>
                <span className={levelText[event.level]}>{event.text}</span>
              </div>
            ))}
            {phase === "running" && (
              <div className="mt-1 flex items-center gap-2 px-2 text-brand">
                <span className="animate-blink">▍</span>
                <span className="text-faint">working…</span>
              </div>
            )}
          </div>
          <div className="flex items-center justify-between border-t border-line px-4 py-2 font-mono text-[9.5px] text-faint">
            <span>{visible.length} events · log compacted</span>
            <span>{scenario.skippedSteps.length > 0 ? "2 steps skipped" : "7 steps"}</span>
          </div>
        </Panel>

        <div className="space-y-4">
          <GateCard
            scenario={scenario}
            phase={phase}
            approved={approved}
            onApprove={onApprove}
            onReject={onReject}
            onOpenReport={onOpenReport}
          />

          <Panel>
            <PanelHeader
              eyebrow="team"
              title="Agent roster"
              right={<Chip>{AGENTS.length} sub-agents</Chip>}
            />
            <div className="divide-y divide-line">
              {AGENTS.map((agent) => {
                const state = agentStates[agent.id];
                const tone =
                  state === "done"
                    ? "ok"
                    : state === "failed"
                      ? "bad"
                      : state === "quarantined"
                        ? "warn"
                        : state === "running"
                          ? "brand"
                          : "idle";
                return (
                  <div key={agent.id} className="flex items-center gap-3 px-4 py-2.5">
                    <StatusDot tone={tone} pulse={state === "running"} />
                    <span className="text-[12.5px]">{agent.name}</span>
                    <span className="ml-auto font-mono text-[9.5px] tracking-[0.08em] text-faint uppercase">
                      {state}
                    </span>
                  </div>
                );
              })}
            </div>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center justify-between">
              <Eyebrow>escalation</Eyebrow>
              <Lock className="size-3 text-faint" />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <div className="rounded-lg border border-line bg-canvas/60 px-3 py-2">
                <p className="font-mono text-[9px] text-faint uppercase">attempts</p>
                <p className="mt-1 font-mono text-[13px]">
                  {scenario.attemptsUsed}
                  <span className="text-faint"> / 3</span>
                </p>
              </div>
              <div className="rounded-lg border border-line bg-canvas/60 px-3 py-2">
                <p className="font-mono text-[9px] text-faint uppercase">signature</p>
                <p className="mt-1 font-mono text-[13px]">
                  {scenario.id === "quarantine" ? "1×" : "2×"}
                  <span className="text-faint"> repeat</span>
                </p>
              </div>
            </div>
            <p className="mt-3 text-[11px] leading-relaxed text-faint">
              The run stops when either threshold trips. Nothing retries silently.
            </p>
          </Panel>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {[
          {
            label: "model split",
            value: "Fast triage · stronger repair",
            note: "Free tiers only. Reason: cost, latency, and log privacy.",
          },
          {
            label: "tools",
            value: "GitHub MCP · registry MCP",
            note: "Registry is synthetic for the demo. Skill: dependency-repair.",
          },
          {
            label: "escalation contract",
            value: "Paused until a human answers",
            note: "The exact question is in the handoff report, not the log.",
          },
        ].map((item) => (
          <Panel key={item.label} className="px-4 py-3">
            <p className="font-mono text-[9px] tracking-[0.12em] text-faint uppercase">
              {item.label}
            </p>
            <p className="mt-1 text-[12.5px] text-ink/85">{item.value}</p>
            <p className="mt-1 text-[11px] leading-relaxed text-faint">{item.note}</p>
          </Panel>
        ))}
      </div>
    </div>
  );
}

function StepRail({
  current,
  skipped,
  phase,
}: {
  current: number;
  skipped: number[];
  phase: Phase;
}) {
  return (
    <Panel className="overflow-x-auto px-4 py-3">
      <ol className="flex min-w-[720px] items-center gap-1.5">
        {STEPS.map((label, index) => {
          const isSkipped = skipped.includes(index);
          const done = index < current;
          const active = index === current && phase !== "done";
          return (
            <li key={label} className="flex flex-1 items-center gap-2">
              <span
                className={cn(
                  "grid size-7 shrink-0 place-items-center rounded-full border font-mono text-[10px] transition-colors",
                  done && "border-brand/40 bg-brand/15 text-brand",
                  active && "border-brand bg-brand text-[#1a0a02]",
                  !done && !active && "border-line-2 text-faint",
                  isSkipped && "border-dashed",
                )}
              >
                {isSkipped ? "—" : done ? <Check className="size-3" /> : index + 1}
              </span>
              <div className="min-w-0">
                <p
                  className={cn(
                    "truncate text-[11.5px]",
                    active ? "text-ink" : done ? "text-muted" : "text-faint",
                  )}
                >
                  {label}
                </p>
                <p className="font-mono text-[8.5px] tracking-[0.08em] text-faint uppercase">
                  {isSkipped ? "skip" : done ? "done" : active ? "active" : "queued"}
                </p>
              </div>
              {index < STEPS.length - 1 && (
                <span
                  className={cn(
                    "ml-1 hidden h-px flex-1 sm:block",
                    done ? "bg-brand/30" : "bg-line",
                  )}
                />
              )}
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

function GateCard({
  scenario,
  phase,
  approved,
  onApprove,
  onReject,
  onOpenReport,
}: {
  scenario: Scenario;
  phase: Phase;
  approved: boolean;
  onApprove: () => void;
  onReject: () => void;
  onOpenReport: () => void;
}) {
  const gate = scenario.gate;
  const waiting = phase === "awaiting";
  const rejected = phase === "rejected";
  const closed = phase === "done";

  if (!waiting && !approved && !rejected && !closed) {
    return (
      <Panel className="px-4 py-4">
        <div className="flex items-center gap-2">
          <Lock className="size-3.5 text-faint" />
          <p className="text-[12px] text-muted">Approval gate armed</p>
          <Chip className="ml-auto">step 06</Chip>
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-faint">
          Nothing irreversible can happen without a human. The run pauses here before any
          pin, revert, removal or pull request.
        </p>
      </Panel>
    );
  }

  return (
    <Panel
      className={cn(
        "overflow-hidden",
        waiting && "border-brand/35 shadow-[0_0_60px_-24px_rgba(255,154,92,0.55)]",
        rejected && "border-bad/30",
      )}
    >
      <div
        className={cn(
          "flex items-center justify-between border-b border-line px-4 py-3",
          waiting && "bg-brand/[0.07]",
          rejected && "bg-bad/[0.05]",
        )}
      >
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "relative flex size-1.5",
              waiting && "animate-none",
            )}
          >
            {waiting && <span className="absolute inset-0 rounded-full bg-brand opacity-60 animate-halo" />}
            <span
              className={cn(
                "relative size-1.5 rounded-full",
                waiting && "bg-brand",
                approved && "bg-ok",
                rejected && "bg-bad",
                closed && "bg-ok",
              )}
            />
          </span>
          <span className="font-mono text-[9.5px] tracking-[0.12em] uppercase">
            {gate.kind === "escalation" ? "escalation" : "approval gate"}
          </span>
        </div>
        <span className="font-mono text-[9.5px] text-faint">00:00:48</span>
      </div>

      <div className="p-4">
        <h3 className="text-[15px] leading-snug font-medium">{gate.title}</h3>
        <p className="mt-2 text-[11.5px] leading-relaxed text-muted">{gate.detail}</p>

        <div className="mt-3 space-y-1.5 rounded-lg border border-line bg-canvas/50 p-2.5">
          {gate.effects.map((effect) => (
            <p key={effect} className="flex items-start gap-2 font-mono text-[10px] text-muted">
              <ArrowUpRight className="mt-0.5 size-3 shrink-0 text-brand/60" />
              {effect}
            </p>
          ))}
        </div>

        {waiting ? (
          <div className="mt-4 flex flex-col gap-2">
            <button
              type="button"
              onClick={onApprove}
              className="inline-flex h-9 items-center justify-center gap-2 rounded-lg bg-brand text-[12.5px] font-medium text-[#1a0a02] transition-colors hover:bg-brand-2"
            >
              <Check className="size-3.5" />
              {gate.approveLabel}
            </button>
            <button
              type="button"
              onClick={onReject}
              className="inline-flex h-8 items-center justify-center gap-2 rounded-lg border border-line-2 text-[11.5px] text-muted transition-colors hover:text-ink"
            >
              <X className="size-3.5" />
              {gate.rejectLabel}
            </button>
          </div>
        ) : (
          <div className="mt-4 space-y-2">
            <div
              className={cn(
                "flex items-center gap-2 rounded-lg border px-3 py-2 font-mono text-[10px]",
                rejected
                  ? "border-bad/25 bg-bad/[0.06] text-bad/90"
                  : "border-ok/25 bg-ok/[0.06] text-ok/90",
              )}
            >
              {rejected ? <X className="size-3" /> : <Check className="size-3" />}
              {rejected
                ? "Returned to Bisect — nothing written"
                : approved
                  ? "Approved by operator — changes applied"
                  : "Run closed — nothing left to approve"}
            </div>
            <button
              type="button"
              onClick={onOpenReport}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-line px-3 py-2 text-[11px] text-muted transition-colors hover:text-ink"
            >
              <FileText className="size-3" />
              Open the handoff report
            </button>
          </div>
        )}

        <p className="mt-3 flex items-center gap-1.5 font-mono text-[9px] text-faint">
          <Lock className="size-2.5" />
          agent idle until this returns
        </p>
      </div>
    </Panel>
  );
}

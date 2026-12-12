"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  Check,
  FileText,
  GitBranch,
  LayoutDashboard,
  LoaderCircle,
  PackageSearch,
  Play,
  RefreshCw,
  Settings,
  Shield,
  X,
} from "lucide-react";

import { Chip, Eyebrow, Panel, StatusDot, Wordmark } from "@/components/ui/kit";
import { ThemeToggle } from "@/components/ui/theme";

type ConsolePanel = "overview" | "agents" | "sandbox" | "versions" | "benchmarks" | "report" | "settings";

const CONSOLE_PANELS: { id: ConsolePanel; label: string; icon: typeof Activity }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "agents", label: "Agents", icon: Bot },
  { id: "sandbox", label: "Sandbox", icon: Shield },
  { id: "versions", label: "Versions", icon: GitBranch },
  { id: "benchmarks", label: "Benchmarks", icon: BarChart3 },
  { id: "report", label: "Report", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

type BackendHealth = {
  status: string;
  api: { available: boolean };
  persistence: { available: boolean };
  sandbox: { available: boolean; mode: string; reason: string | null };
  agent_integration?: { status: string };
};

type RegistryMetadata = {
  mode: string;
  package_name: string;
  latest_version: string | null;
  versions: string[];
  source: string;
};

type BackendRun = {
  run_id: string;
  state: string;
  package_name: string;
  failing_version: string;
  original_version: string | null;
  project_snapshot: string;
  attempt_count: number;
  error_signature: string | null;
  repeated_error_count: number;
  created_at: string;
  updated_at: string;
  detonation?: {
    status: string;
    suspicious: boolean | null;
    reason: string;
    observed_only: boolean;
    package_name?: string;
    package_version?: string;
    file_access_events: Record<string, unknown>[];
    network_access_events: Record<string, unknown>[];
  };
  bisect?: {
    status: string;
    winner: string | null;
    confidence: string;
    reason?: string;
    candidate_outcomes: { candidate_version: string; status: string; error: string | null }[];
  };
  benchmark?: Record<string, unknown>;
};

type RunEvent = {
  id: number;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
};

type RunAttempt = {
  id: number;
  candidate_version: string;
  status: string;
  error_signature: string | null;
  log_lines: string[];
  evidence: Record<string, unknown>;
  duration_ms: number | null;
};

type RunReport = {
  state: string;
  error_class: string | null;
  attempts: RunAttempt[];
  winner: string | null;
  benchmark_rows: Record<string, unknown>[];
  next_action: string;
};

type Approval = {
  proposed_action: string;
  reason: string;
  evidence: Record<string, unknown>;
  risk_level: string;
  status: string;
  decision: string | null;
  decision_maker: string | null;
};

type Handoff = {
  exact_question: string;
  stop_reason: string;
  what_was_attempted: string[];
  key_log_lines: string[];
};

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  const text = await response.text();
  let body: unknown;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    throw new Error(`Backend returned invalid JSON (HTTP ${response.status})`);
  }
  if (!response.ok) {
    const detail =
      typeof body === "object" && body !== null && "detail" in body
        ? String(body.detail)
        : response.statusText;
    throw new Error(`Backend request failed (HTTP ${response.status}): ${detail}`);
  }
  return body as T;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function isHandoffState(state: string): boolean {
  return state === "ESCALATED" || state === "QUARANTINED";
}

export function BackendConsole() {
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [packageName, setPackageName] = useState("");
  const [failingVersion, setFailingVersion] = useState("");
  const [originalVersion, setOriginalVersion] = useState("");
  const [metadata, setMetadata] = useState<RegistryMetadata | null>(null);
  const [run, setRun] = useState<BackendRun | null>(null);
  const [activePanel, setActivePanel] = useState<ConsolePanel>("overview");
  const [recentRuns, setRecentRuns] = useState<BackendRun[]>([]);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [report, setReport] = useState<RunReport | null>(null);
  const [approval, setApproval] = useState<Approval | null>(null);
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  const [busy, setBusy] = useState(false);
  const [lookupBusy, setLookupBusy] = useState(false);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshHealth = useCallback(async (signal?: AbortSignal) => {
    const current = await apiRequest<BackendHealth>("/api/v1/health", { signal });
    setHealth(current);
    setHealthError(null);
    return current;
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      refreshHealth(controller.signal),
      apiRequest<BackendRun[]>("/api/v1/runs?limit=20", { signal: controller.signal }),
    ])
      .then(([, storedRuns]) => setRecentRuns(storedRuns))
      .catch((requestError: unknown) => {
        if (controller.signal.aborted) return;
        setHealthError(errorMessage(requestError));
      });
    return () => controller.abort();
  }, [refreshHealth]);

  const refreshRun = useCallback(async (runId: string) => {
    const [current, currentEvents, currentReport] = await Promise.all([
      apiRequest<BackendRun>(`/api/v1/runs/${encodeURIComponent(runId)}`),
      apiRequest<RunEvent[]>(`/api/v1/runs/${encodeURIComponent(runId)}/events`),
      apiRequest<RunReport>(`/api/v1/runs/${encodeURIComponent(runId)}/report`),
    ]);
    const hasApprovalEvent = currentEvents.some((event) => event.event_type.startsWith("approval."));
    const currentApproval = hasApprovalEvent
      ? await apiRequest<Approval>(`/api/v1/runs/${encodeURIComponent(runId)}/approval`)
      : null;
    const currentHandoff = isHandoffState(current.state)
      ? await apiRequest<Handoff>(`/api/v1/runs/${encodeURIComponent(runId)}/handoff`)
      : null;
    setRun(current);
    setEvents(currentEvents);
    setReport(currentReport);
    setApproval(currentApproval);
    setHandoff(currentHandoff);
    setRecentRuns((items) =>
      [current, ...items.filter((item) => item.run_id !== current.run_id)].slice(0, 20),
    );
  }, []);

  const lookupPackage = async () => {
    const normalizedName = packageName.trim();
    if (!normalizedName) {
      setError("Enter a package name before looking it up.");
      return;
    }
    setLookupBusy(true);
    setError(null);
    try {
      const result = await apiRequest<RegistryMetadata>(
        `/api/v1/mcp/official-registry/${encodeURIComponent(normalizedName)}`,
      );
      setMetadata(result);
      setPackageName(result.package_name);
      if (result.latest_version) setFailingVersion(result.latest_version);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLookupBusy(false);
    }
  };

  const startRun = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setRun(null);
    setEvents([]);
    setReport(null);
    setApproval(null);
    setHandoff(null);
    try {
      const created = await apiRequest<BackendRun>("/api/v1/runs", {
        method: "POST",
        body: JSON.stringify({
          package_name: packageName.trim(),
          failing_version: failingVersion.trim(),
          original_version: originalVersion.trim() || null,
        }),
      });
      setRun(created);
      setRecentRuns((items) =>
        [created, ...items.filter((item) => item.run_id !== created.run_id)].slice(0, 20),
      );
      await refreshRun(created.run_id);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  const decideApproval = async (decision: "approve" | "reject") => {
    if (!run) return;
    setDecisionBusy(true);
    setError(null);
    try {
      const updated = await apiRequest<Approval>(
        `/api/v1/runs/${encodeURIComponent(run.run_id)}/approval`,
        {
          method: "POST",
          body: JSON.stringify({ decision, decision_maker: "local operator" }),
        },
      );
      setApproval(updated);
      try {
        await refreshRun(run.run_id);
      } catch (refreshError) {
        setError(`Decision recorded, but refreshing the run failed: ${errorMessage(refreshError)}`);
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setDecisionBusy(false);
    }
  };

  const apiAvailable = health?.api.available && health.persistence.available;

  return (
    <div className="min-h-dvh bg-canvas-2 text-ink">
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/90 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-[1320px] items-center justify-between px-4 sm:px-6">
          <Wordmark />
          <div className="flex items-center gap-3">
            <Chip tone={apiAvailable ? "ok" : healthError ? "bad" : "neutral"}>
              <StatusDot tone={apiAvailable ? "ok" : healthError ? "bad" : "idle"} />
              {healthError ? "backend unavailable" : apiAvailable ? "live backend" : "checking backend"}
            </Chip>
            <a
              href="/"
              className="hidden text-[12px] text-muted transition-colors hover:text-ink sm:inline"
            >
              Back to site
            </a>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1120px] space-y-5 px-4 py-8 sm:px-6">
        <div>
          <Eyebrow>package patrol · backend console</Eyebrow>
          <h1 className="mt-2 text-2xl font-medium tracking-tight sm:text-3xl">
            Run a backend analysis
          </h1>
          <p className="mt-2 max-w-[75ch] text-[13px] leading-relaxed text-muted">
            Runs, events, reports, and approval decisions below come from the backend API and
            are persisted by the backend. Package metadata lookup uses the configured official
            Python registry.
          </p>
        </div>

        <BackendStatus
          health={health}
          error={healthError}
          onRefresh={() => {
            setHealthError(null);
            refreshHealth().catch((requestError: unknown) => setHealthError(errorMessage(requestError)));
          }}
        />

        {recentRuns.length > 0 && (
          <Panel className="p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <Eyebrow>persisted history</Eyebrow>
                <h2 className="mt-1 text-[14px] font-medium">Recent backend runs</h2>
              </div>
              <span className="text-[10px] text-faint">Loaded from GET /api/v1/runs</span>
            </div>
            <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
              {recentRuns.map((item) => (
                <button
                  key={item.run_id}
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setBusy(true);
                    setError(null);
                    refreshRun(item.run_id)
                      .catch((requestError: unknown) => setError(errorMessage(requestError)))
                      .finally(() => setBusy(false));
                  }}
                  className="min-w-[210px] rounded-lg border border-line px-3 py-2 text-left transition-colors hover:border-brand/40 disabled:opacity-50"
                >
                  <span className="block truncate font-mono text-[10px] text-faint">{item.run_id}</span>
                  <span className="mt-1 block truncate text-[11px] text-ink">
                    {item.package_name} {item.failing_version}
                  </span>
                  <span className="mt-1 block font-mono text-[9px] text-muted">{item.state}</span>
                </button>
              ))}
            </div>
          </Panel>
        )}

        <Panel className="p-5 sm:p-6">
          <div className="mb-5">
            <Eyebrow>new run</Eyebrow>
            <h2 className="mt-1 text-[17px] font-medium">Package details</h2>
          </div>
          <form onSubmit={startRun} className="grid gap-4 md:grid-cols-2">
            <label className="space-y-1.5 text-[12px] text-muted">
              Package name
              <span className="flex gap-2">
                <input
                  required
                  value={packageName}
                  onChange={(event) => {
                    setPackageName(event.target.value);
                    setMetadata(null);
                  }}
                  placeholder="e.g. requests"
                  className="min-w-0 flex-1 rounded-lg border border-line-2 bg-canvas px-3 py-2.5 font-mono text-[13px] text-ink outline-none focus:border-brand/60"
                />
                <button
                  type="button"
                  onClick={lookupPackage}
                  disabled={lookupBusy}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-line-2 px-3 text-[11px] text-muted hover:text-ink disabled:opacity-50"
                >
                  {lookupBusy ? <LoaderCircle className="size-3.5 animate-spin" /> : <PackageSearch className="size-3.5" />}
                  Lookup
                </button>
              </span>
            </label>
            <label className="space-y-1.5 text-[12px] text-muted">
              Failing version
              <input
                required
                list="published-versions"
                value={failingVersion}
                onChange={(event) => setFailingVersion(event.target.value)}
                placeholder="e.g. 2.32.0"
                className="block w-full rounded-lg border border-line-2 bg-canvas px-3 py-2.5 font-mono text-[13px] text-ink outline-none focus:border-brand/60"
              />
              <datalist id="published-versions">
                {(metadata?.versions ?? []).slice(-30).reverse().map((version) => (
                  <option key={version} value={version} />
                ))}
              </datalist>
            </label>
            <label className="space-y-1.5 text-[12px] text-muted md:col-span-2">
              Known-good version <span className="text-faint">(optional)</span>
              <input
                value={originalVersion}
                onChange={(event) => setOriginalVersion(event.target.value)}
                placeholder="e.g. 2.31.0"
                className="block w-full rounded-lg border border-line-2 bg-canvas px-3 py-2.5 font-mono text-[13px] text-ink outline-none focus:border-brand/60"
              />
            </label>
            {metadata && (
              <p className="text-[11px] text-faint md:col-span-2">
                Registry: {metadata.source} · {metadata.versions.length} published versions · latest{" "}
                {metadata.latest_version ?? "not reported"}
              </p>
            )}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 md:col-span-2">
              <p className="max-w-[72ch] text-[11px] leading-relaxed text-faint">
                Submitting calls <code>POST /api/v1/runs</code>. Package metadata is live, but
                this run form has no project source or test command. The backend will stop
                without guessing candidate results.
              </p>
              <button
                type="submit"
                disabled={busy || !apiAvailable}
                className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-[12px] font-medium text-canvas-2 transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? <LoaderCircle className="size-4 animate-spin" /> : <Play className="size-3.5" />}
                {busy ? "Calling backend…" : "Start backend run"}
              </button>
            </div>
          </form>
        </Panel>

        {error && (
          <div role="alert" className="rounded-xl border border-bad/30 bg-bad/5 px-4 py-3 text-[12px] text-bad">
            {error}
          </div>
        )}

        {run && (
          <RunResult
            run={run}
            events={events}
            report={report}
            approval={approval}
            handoff={handoff}
            health={health}
            activePanel={activePanel}
            onPanelChange={setActivePanel}
            decisionBusy={decisionBusy}
            onRefresh={() => {
              setError(null);
              refreshRun(run.run_id).catch((requestError: unknown) => setError(errorMessage(requestError)));
            }}
            onDecision={decideApproval}
          />
        )}
      </main>
    </div>
  );
}

function BackendStatus({
  health,
  error,
  onRefresh,
}: {
  health: BackendHealth | null;
  error: string | null;
  onRefresh: () => void;
}) {
  return (
    <Panel className="flex flex-wrap items-center justify-between gap-4 px-4 py-3">
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-[11px]">
        <StatusItem label="API" available={health?.api.available ?? false} pending={!health && !error} />
        <StatusItem
          label="Persistence"
          available={health?.persistence.available ?? false}
          pending={!health && !error}
        />
        <StatusItem
          label="Docker sandbox"
          available={health?.sandbox.available ?? false}
          pending={!health && !error}
        />
        {health?.sandbox.reason && <span className="text-warn">{health.sandbox.reason}</span>}
        {health?.agent_integration?.status && (
          <span className="text-faint">Agent integration: {health.agent_integration.status}</span>
        )}
        {error && <span className="text-bad">{error}</span>}
      </div>
      <button
        type="button"
        onClick={onRefresh}
        className="inline-flex items-center gap-1.5 text-[11px] text-muted hover:text-ink"
      >
        <RefreshCw className="size-3" />
        Check backend
      </button>
    </Panel>
  );
}

function StatusItem({
  label,
  available,
  pending,
}: {
  label: string;
  available: boolean;
  pending: boolean;
}) {
  return (
    <span className="inline-flex items-center gap-1.5 text-muted">
      <StatusDot tone={pending ? "idle" : available ? "ok" : "bad"} />
      {label}: {pending ? "checking" : available ? "available" : "unavailable"}
    </span>
  );
}

function RunResult({
  run,
  events,
  report,
  approval,
  handoff,
  health,
  activePanel,
  onPanelChange,
  decisionBusy,
  onRefresh,
  onDecision,
}: {
  run: BackendRun;
  events: RunEvent[];
  report: RunReport | null;
  approval: Approval | null;
  handoff: Handoff | null;
  health: BackendHealth | null;
  activePanel: ConsolePanel;
  onPanelChange: (panel: ConsolePanel) => void;
  decisionBusy: boolean;
  onRefresh: () => void;
  onDecision: (decision: "approve" | "reject") => void;
}) {
  const failed = run.state === "FAILED" || run.state === "QUARANTINED" || run.state === "ESCALATED";
  const stateTone = failed ? "bad" : run.state === "AWAITING_APPROVAL" ? "warn" : "brand";
  const projectAttempts = (report?.attempts ?? []).filter(
    (attempt) => attempt.evidence.project_test === true,
  );
  const projectBenchmarks = (report?.benchmark_rows ?? []).filter(
    (row) => row.measurement_source === "project_test_suite",
  );

  return (
    <section className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <Eyebrow>persisted backend run</Eyebrow>
            <h2 className="mt-1 font-mono text-[15px] font-medium">{run.run_id}</h2>
            <p className="mt-2 text-[12px] text-muted">
              {run.package_name} {run.original_version ? `${run.original_version} → ` : "→ "}
              {run.failing_version}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Chip tone={stateTone}>{run.state.replaceAll("_", " ")}</Chip>
            <button
              type="button"
              onClick={onRefresh}
              aria-label="Refresh backend run"
              className="rounded-lg border border-line-2 p-2 text-muted hover:text-ink"
            >
              <RefreshCw className="size-3.5" />
            </button>
          </div>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <RunMetric label="Attempts" value={String(run.attempt_count)} />
          <RunMetric label="Failure repeats" value={String(run.repeated_error_count)} />
          <RunMetric label="Package execution" value={run.detonation?.status ?? "not run"} />
          <RunMetric label="Test-verified winner" value={report?.winner ?? "none"} />
        </div>
      </Panel>

      <nav className="flex gap-1 overflow-x-auto border-b border-line" aria-label="Run panels">
        {CONSOLE_PANELS.map((item) => {
          const Icon = item.icon;
          const selected = activePanel === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onPanelChange(item.id)}
              aria-current={selected ? "page" : undefined}
              className={`flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-[11px] transition-colors ${
                selected ? "border-brand text-brand" : "border-transparent text-muted hover:text-ink"
              }`}
            >
              <Icon className="size-3.5" />
              {item.label}
            </button>
          );
        })}
      </nav>

      {activePanel === "overview" && (
        <OverviewPanel
          run={run}
          events={events}
          approval={approval}
          handoff={handoff}
          decisionBusy={decisionBusy}
          onDecision={onDecision}
        />
      )}
      {activePanel === "agents" && <AgentsPanel events={events} />}
      {activePanel === "sandbox" && <SandboxPanel run={run} health={health} />}
      {activePanel === "versions" && <VersionsPanel run={run} report={report} />}
      {activePanel === "benchmarks" && <BenchmarksPanel benchmarks={projectBenchmarks} />}
      {activePanel === "report" && (
        <ReportPanel run={run} report={report} handoff={handoff} projectAttempts={projectAttempts} />
      )}
      {activePanel === "settings" && <ConsoleSettings runId={run.run_id} />}
    </section>
  );
}

function OverviewPanel({
  run,
  events,
  approval,
  handoff,
  decisionBusy,
  onDecision,
}: {
  run: BackendRun;
  events: RunEvent[];
  approval: Approval | null;
  handoff: Handoff | null;
  decisionBusy: boolean;
  onDecision: (decision: "approve" | "reject") => void;
}) {
  return (
    <div className="space-y-4">
      {run.detonation && (
        <Panel className="p-5">
          <div className="flex items-start gap-3">
            <Shield className="mt-0.5 size-4 shrink-0 text-brand" />
            <div>
              <Eyebrow>package execution</Eyebrow>
              <p className="mt-1 text-[13px] font-medium">{run.detonation.status.replaceAll("_", " ")}</p>
              <p className="mt-2 text-[11px] leading-relaxed text-muted">{run.detonation.reason}</p>
            </div>
          </div>
        </Panel>
      )}
      <ApprovalPanel approval={approval} decisionBusy={decisionBusy} onDecision={onDecision} />
      {handoff && <HandoffPanel handoff={handoff} />}
      <EventList events={events} />
    </div>
  );
}

function ApprovalPanel({
  approval,
  decisionBusy,
  onDecision,
}: {
  approval: Approval | null;
  decisionBusy: boolean;
  onDecision: (decision: "approve" | "reject") => void;
}) {
  if (!approval) {
    return (
      <Panel className="p-5">
        <Eyebrow>approval gate</Eyebrow>
        <p className="mt-2 text-[12px] text-muted">
          No approval request was recorded. The backend does not create one for an unverified run.
        </p>
      </Panel>
    );
  }
  return (
    <Panel className="p-5 sm:p-6">
      <Eyebrow>backend approval</Eyebrow>
      <h3 className="mt-1 text-[15px] font-medium">{approval.proposed_action}</h3>
      <p className="mt-2 text-[12px] leading-relaxed text-muted">{approval.reason}</p>
      <p className="mt-2 text-[11px] text-faint">
        Risk: {approval.risk_level} · status: {approval.status}
      </p>
      {approval.status === "pending" && (
        <div className="mt-4 flex gap-2">
          <button
            type="button"
            disabled={decisionBusy}
            onClick={() => onDecision("approve")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-ok/15 px-3 py-2 text-[11px] text-ok disabled:opacity-50"
          >
            <Check className="size-3.5" /> Approve
          </button>
          <button
            type="button"
            disabled={decisionBusy}
            onClick={() => onDecision("reject")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-bad/10 px-3 py-2 text-[11px] text-bad disabled:opacity-50"
          >
            <X className="size-3.5" /> Reject
          </button>
        </div>
      )}
      {approval.status !== "pending" && (
        <p className="mt-4 text-[11px] text-warn">
          The decision is stored by the backend; this backend does not apply source changes.
        </p>
      )}
    </Panel>
  );
}

function HandoffPanel({ handoff }: { handoff: Handoff }) {
  return (
    <Panel className="p-5 sm:p-6">
      <Eyebrow>backend handoff</Eyebrow>
      <p className="mt-2 text-[13px]">{handoff.exact_question}</p>
      <p className="mt-2 text-[11px] text-faint">Stop reason: {handoff.stop_reason}</p>
      {handoff.what_was_attempted.length > 0 && (
        <ul className="mt-3 list-inside list-disc space-y-1 text-[11px] text-muted">
          {handoff.what_was_attempted.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}
        </ul>
      )}
    </Panel>
  );
}

function EventList({ events }: { events: RunEvent[] }) {
  return (
    <Panel className="overflow-hidden">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <div>
          <Eyebrow>persisted backend records</Eyebrow>
          <h3 className="mt-1 text-[14px] font-medium">Run events</h3>
        </div>
        <Chip>{events.length} events</Chip>
      </div>
      {events.length ? (
        <ol className="divide-y divide-line">
          {events.map((event) => (
            <li key={event.id} className="grid gap-1 px-5 py-3 sm:grid-cols-[190px_1fr] sm:gap-4">
              <span className="font-mono text-[10px] text-faint">
                {new Date(event.created_at).toLocaleString()}
              </span>
              <div className="min-w-0">
                <p className="font-mono text-[11px] text-brand">{event.event_type}</p>
                {Object.keys(event.payload).length > 0 && (
                  <pre className="mt-1 overflow-x-auto whitespace-pre-wrap break-words text-[10px] leading-relaxed text-muted">
                    {JSON.stringify(event.payload, null, 2)}
                  </pre>
                )}
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="px-5 py-6 text-[12px] text-faint">No backend events returned.</p>
      )}
    </Panel>
  );
}

function AgentsPanel({ events }: { events: RunEvent[] }) {
  const stages = [
    { name: "Orchestration", matches: (type: string) => type.startsWith("run.") && !/triag|deton|bisect|benchmark/.test(type) },
    { name: "Triage", matches: (type: string) => type.includes("triag") },
    { name: "Sandbox", matches: (type: string) => type.includes("deton") || type.includes("quarantin") },
    { name: "Version analysis", matches: (type: string) => type.includes("bisect") || type.includes("attempt") },
    { name: "Benchmark", matches: (type: string) => type.includes("benchmark") },
    { name: "Approval", matches: (type: string) => type.includes("approval") },
  ];

  return (
    <div className="space-y-4">
      <Panel className="p-5">
        <div className="flex items-start gap-3">
          <Activity className="mt-0.5 size-4 shrink-0 text-brand" />
          <div>
            <Eyebrow>workflow activity</Eyebrow>
            <p className="mt-1 text-[12px] leading-relaxed text-muted">
              These stages are derived from persisted lifecycle events. The backend does not
              currently return independent AI-agent traces, so none are fabricated here.
            </p>
          </div>
        </div>
      </Panel>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {stages.map((stage) => {
          const stageEvents = events.filter((event) => stage.matches(event.event_type));
          return (
            <Panel key={stage.name} className="p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-[12px] font-medium">{stage.name}</h3>
                <Chip>{stageEvents.length ? `${stageEvents.length} events` : "no activity"}</Chip>
              </div>
              {stageEvents.length > 0 && (
                <p className="mt-2 truncate font-mono text-[10px] text-muted">
                  Latest: {stageEvents[stageEvents.length - 1].event_type}
                </p>
              )}
            </Panel>
          );
        })}
      </div>
      <EventList events={events} />
    </div>
  );
}

function SandboxPanel({
  run,
  health,
}: {
  run: BackendRun;
  health: BackendHealth | null;
}) {
  const detonation = run.detonation;
  return (
    <div className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Eyebrow>isolated package execution</Eyebrow>
            <h3 className="mt-1 text-[14px] font-medium">Docker sandbox</h3>
          </div>
          <Chip tone={health?.sandbox.available ? "ok" : "neutral"}>
            {health ? (health.sandbox.available ? "runtime available" : "runtime unavailable") : "checking"}
          </Chip>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-muted">
          {health?.sandbox.reason ?? `Mode: ${health?.sandbox.mode ?? "health not loaded"}.`}
        </p>
        <div className="mt-4 rounded-lg border border-line bg-canvas/50 p-3">
          <p className="text-[10px] text-faint">This run’s package execution</p>
          <p className="mt-1 text-[12px] font-medium">
            {detonation?.status.replaceAll("_", " ") ?? "No detonation result"}
          </p>
          <p className="mt-1 text-[11px] text-muted">
            {detonation?.reason ?? "The backend did not return package-execution evidence."}
          </p>
        </div>
      </Panel>
      <Panel className="p-5">
        <Eyebrow>observed activity</Eyebrow>
        {detonation && (detonation.file_access_events.length > 0 || detonation.network_access_events.length > 0) ? (
          <pre className="mt-3 overflow-x-auto whitespace-pre-wrap break-words text-[10px] text-muted">
            {JSON.stringify(
              { file_access_events: detonation.file_access_events, network_access_events: detonation.network_access_events },
              null,
              2,
            )}
          </pre>
        ) : (
          <p className="mt-2 text-[11px] text-muted">
            No package activity was captured. A sandbox service being available does not mean this run executed package code.
          </p>
        )}
      </Panel>
    </div>
  );
}

function VersionsPanel({ run, report }: { run: BackendRun; report: RunReport | null }) {
  const attempts = report?.attempts ?? [];
  return (
    <div className="space-y-4">
      <Panel className="p-5">
        <Eyebrow>candidate version analysis</Eyebrow>
        <p className="mt-2 text-[12px] text-muted">
          {run.bisect?.reason ?? "No bisection details were returned by the backend."}
        </p>
        <p className="mt-2 text-[11px] text-faint">
          Status: {run.bisect?.status ?? "not reported"} · confidence: {run.bisect?.confidence ?? "none"} · verified winner: {report?.winner ?? "none"}
        </p>
      </Panel>
      {attempts.length > 0 ? (
        <Panel className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-[11px]">
              <thead className="border-b border-line text-faint">
                <tr>
                  <th className="px-5 py-3 font-normal">Candidate</th>
                  <th className="py-3 font-normal">Recorded result</th>
                  <th className="py-3 font-normal">Verification</th>
                  <th className="py-3 font-normal">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {attempts.map((attempt) => {
                  const verified = attempt.evidence.project_test === true;
                  return (
                    <tr key={attempt.id}>
                      <td className="px-5 py-3 font-mono">{attempt.candidate_version}</td>
                      <td className="py-3">{attempt.status}</td>
                      <td className="py-3">{verified ? "project test evidence" : "unverified legacy record"}</td>
                      <td className="py-3">{attempt.duration_ms ?? "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="px-5 py-3 text-[10px] text-warn">
            Historical attempt rows without project-test evidence are displayed for audit only and are not treated as passing candidates.
          </p>
        </Panel>
      ) : (
        <EmptyPanel message="No candidate versions were tested for this run." />
      )}
    </div>
  );
}

function BenchmarksPanel({ benchmarks }: { benchmarks: Record<string, unknown>[] }) {
  return (
    <Panel className="p-5 sm:p-6">
      <Eyebrow>project test benchmarks</Eyebrow>
      {benchmarks.length > 0 ? (
        <pre className="mt-3 overflow-x-auto whitespace-pre-wrap break-words text-[10px] text-muted">
          {JSON.stringify(benchmarks, null, 2)}
        </pre>
      ) : (
        <p className="mt-2 text-[12px] leading-relaxed text-muted">
          No benchmark was recorded from a project test suite. Historical synthetic benchmark
          values are intentionally omitted rather than presented as package performance results.
        </p>
      )}
    </Panel>
  );
}

function ReportPanel({
  run,
  report,
  handoff,
  projectAttempts,
}: {
  run: BackendRun;
  report: RunReport | null;
  handoff: Handoff | null;
  projectAttempts: RunAttempt[];
}) {
  return (
    <div className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <Eyebrow>backend run report</Eyebrow>
        <h3 className="mt-1 text-[15px] font-medium">{report?.state ?? run.state}</h3>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <RunMetric label="Error class" value={report?.error_class ?? "not verified"} />
          <RunMetric label="Test-verified winner" value={report?.winner ?? "none"} />
          <RunMetric label="Project-test attempts" value={String(projectAttempts.length)} />
          <RunMetric label="Next action" value={report?.next_action ?? "refresh report"} />
        </div>
        {report && report.attempts.some((attempt) => attempt.evidence.project_test !== true) && (
          <p className="mt-4 text-[11px] text-warn">
            Some historical attempt records lack project-test evidence. They are excluded from the verified winner.
          </p>
        )}
      </Panel>
      {handoff ? <HandoffPanel handoff={handoff} /> : <EmptyPanel message="No handoff was recorded for this run." />}
    </div>
  );
}

function ConsoleSettings({ runId }: { runId: string }) {
  return (
    <div className="space-y-4">
      <Panel className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <Eyebrow>appearance</Eyebrow>
          <p className="mt-1 text-[12px] text-muted">Theme preference is stored in this browser.</p>
        </div>
        <ThemeToggle />
      </Panel>
      <Panel className="p-5">
        <Eyebrow>run input and evidence</Eyebrow>
        <dl className="mt-3 grid gap-3 text-[11px] sm:grid-cols-2">
          <div><dt className="text-faint">Run ID</dt><dd className="mt-1 break-all font-mono">{runId}</dd></div>
          <div><dt className="text-faint">Project source / test command</dt><dd className="mt-1 text-muted">Not attached to this run</dd></div>
          <div><dt className="text-faint">Persistence</dt><dd className="mt-1 text-muted">Backend API</dd></div>
          <div><dt className="text-faint">Result policy</dt><dd className="mt-1 text-muted">No winner without project-test evidence</dd></div>
        </dl>
      </Panel>
    </div>
  );
}

function EmptyPanel({ message }: { message: string }) {
  return (
    <Panel className="p-5">
      <p className="text-[12px] text-muted">{message}</p>
    </Panel>
  );
}

function RunMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-canvas/50 px-3 py-2.5">
      <p className="text-[10px] text-faint">{label}</p>
      <p className="mt-1 truncate font-mono text-[12px] text-ink" title={value}>{value}</p>
    </div>
  );
}

import Link from "next/link";
import {
  ArrowRight,
  Check,
  CircleSlash,
  FileWarning,
  GitBranch,
  Lock,
  ShieldAlert,
  Timer,
  X,
} from "lucide-react";

import { NumberTicker, Reveal, SpotlightCard } from "@/components/ui/motion";
import {
  Chip,
  Eyebrow,
  Panel,
  SectionHeading,
  StatusDot,
} from "@/components/ui/kit";
import { CAPABILITIES } from "@/lib/scenarios";

const steps = [
  {
    n: "01",
    title: "Trigger",
    body: "A dependency bump or a failing build lands as a lockfile change or a CI log. The run starts from the artefact, not from a chat prompt.",
    agent: "Orchestrator",
    tools: ["lockfile watcher", "CI log"],
    human: false,
  },
  {
    n: "02",
    title: "Triage",
    body: "Compacts the log to the failing frames and classifies the error: version drift, API rename, transitive conflict, or a visibility/module error.",
    agent: "Triage agent",
    tools: ["log compactor", "error classifier"],
    human: false,
  },
  {
    n: "03",
    title: "Detonation",
    body: "Installs the package in a sandbox with bait files and a canary, watching file and network access. A malicious package is quarantined and the run stops.",
    agent: "Detonation agent",
    tools: ["sandbox", "fs / net watch", ".env.canary"],
    human: false,
  },
  {
    n: "04",
    title: "Bisect",
    body: "Searches versions the way git bisect does, with the test suite as the judge. Order of attempts: pin, patch the calling code, alternative package, then remove if unused.",
    agent: "Bisect agent",
    tools: ["registry MCP", "test runner", "AST check"],
    human: false,
  },
  {
    n: "05",
    title: "Benchmark",
    body: "Scores every working candidate on compile time, response time and output accuracy — tests plus golden outputs captured from the old version.",
    agent: "Benchmark agent",
    tools: ["compile timer", "p95 probe", "golden outputs"],
    human: false,
  },
  {
    n: "06",
    title: "Approval gate",
    body: "Pauses before any revert, remove, pin or PR. One screen: what will change, what it costs, and what happens if you say no.",
    agent: "Human operator",
    tools: ["tool approval", "diff preview"],
    human: true,
  },
  {
    n: "07",
    title: "Report",
    body: "What broke, what was tried, the winner and the next action. Written to be read in under two minutes, with the exact question when the agent gave up.",
    agent: "Orchestrator",
    tools: ["handoff report", "memory write"],
    human: false,
  },
];

export function StatsBand() {
  const stats = [
    { value: 7, suffix: "", label: "steps in the workflow", note: "trigger → report" },
    { value: 4, suffix: "", label: "sub-agents, separate contexts", note: "no mixed diagnosis" },
    { value: 3, suffix: "", label: "attempts before it stops", note: "same signature twice = stop" },
    { value: 2, suffix: " min", label: "to read the handoff", note: "one decision, one screen" },
  ];

  return (
    <section className="mx-auto max-w-[1180px] px-5 py-16">
      <div className="grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <div key={stat.label} className="bg-canvas px-6 py-7">
            <div className="flex items-baseline gap-1 text-[38px] leading-none font-medium tracking-[-0.04em]">
              <span className="text-brand/50">/</span>
              <NumberTicker value={stat.value} suffix={stat.suffix} />
            </div>
            <p className="mt-3 text-[13px] text-ink/85">{stat.label}</p>
            <p className="mt-1 font-mono text-[10px] tracking-[0.06em] text-faint uppercase">
              {stat.note}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}

export function Workflow() {
  return (
    <section id="workflow" className="relative mx-auto max-w-[1180px] scroll-mt-24 px-5 py-20">
      <SectionHeading
        index="/ 01"
        label="The workflow"
        title={
          <>
            Seven steps, four tools, <span className="text-faint">one stopping rule.</span>
          </>
        }
        copy="The work is multi-step and uses several tools: registry, repo, sandbox and test runner. It can fail midway, and the final action is irreversible enough to need a human."
      />

      <div className="mt-14 border-t border-line">
        {steps.map((step, index) => (
          <Reveal key={step.n} delay={index * 0.03}>
            <div className="group grid gap-3 border-b border-line py-6 transition-colors hover:bg-tint md:grid-cols-[64px_1fr_190px] md:gap-8">
              <span className="font-mono text-[11px] tracking-[0.1em] text-faint transition-colors group-hover:text-brand">
                {step.n}
              </span>
              <div>
                <h3 className="flex flex-wrap items-center gap-2 text-[19px] font-medium tracking-[-0.015em]">
                  {step.title}
                  {step.human && <Chip tone="brand">Human</Chip>}
                </h3>
                <p className="mt-2 max-w-[62ch] text-[14px] leading-relaxed text-muted">
                  {step.body}
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {step.tools.map((tool) => (
                    <span
                      key={tool}
                      className="rounded border border-line px-1.5 py-0.5 font-mono text-[9.5px] tracking-[0.04em] text-faint"
                    >
                      {tool}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex items-center gap-2 md:justify-end">
                <StatusDot tone={step.human ? "brand" : "ok"} />
                <span className="font-mono text-[10px] tracking-[0.08em] text-muted uppercase">
                  {step.agent}
                </span>
              </div>
            </div>
          </Reveal>
        ))}
      </div>
    </section>
  );
}

export function Drills() {
  return (
    <section id="drills" className="relative mx-auto max-w-[1180px] scroll-mt-24 px-5 py-20">
      <div className="flex flex-col gap-8 md:flex-row md:items-end md:justify-between">
        <SectionHeading
          index="/ 02"
          label="Failure drills"
          title={
            <>
              It knows <span className="text-brand">when to quit.</span>
            </>
          }
          copy="Three demonstrations that the agent recovers when it can, and hands off when it cannot — with the log lines that justify the decision."
        />
        <div className="shrink-0 font-mono text-[10px] tracking-[0.12em] text-faint uppercase">
          synthetic repositories only
        </div>
      </div>

      <div className="mt-12 grid gap-4 lg:grid-cols-3">
        <Reveal>
          <Panel sheen className="h-full overflow-hidden">
            <div className="relative h-44 border-b border-line bg-canvas-2 p-4">
              <div className="space-y-1.5">
                {[
                  ["3.0.0", "fail"],
                  ["2.9.0", "fail"],
                  ["2.7.0", "fail"],
                  ["2.4.0", "pass"],
                ].map(([version, result]) => (
                  <div
                    key={version}
                    className="flex items-center justify-between rounded-md border border-line bg-panel/80 px-2.5 py-1.5 font-mono text-[10.5px]"
                  >
                    <span className="text-muted">{version}</span>
                    {result === "pass" ? (
                      <span className="flex items-center gap-1 text-ok">
                        <Check className="size-3" /> 214 passed
                      </span>
                    ) : (
                      <span className="flex items-center gap-1 text-bad/80">
                        <X className="size-3" /> 6 failed
                      </span>
                    )}
                  </div>
                ))}
              </div>
              <div className="pointer-events-none absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-canvas-2 to-transparent" />
            </div>
            <div className="p-6">
              <Eyebrow className="mb-2">Drill 01</Eyebrow>
              <h3 className="text-[17px] font-medium">Bump breaks the tests</h3>
              <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                Bisects to the last good version, proves the rename, then proposes the pin
                or the call-site patch with a benchmark behind it.
              </p>
            </div>
          </Panel>
        </Reveal>

        <Reveal delay={0.06}>
          <Panel sheen className="h-full overflow-hidden">
            <div className="relative h-44 border-b border-line bg-canvas-2 p-4">
              <div className="flex h-full items-center justify-center gap-3 font-mono text-[10px]">
                <span className="rounded-md border border-line bg-panel px-2 py-1 text-muted">
                  checkout/app.py
                </span>
                <span className="text-faint">→</span>
                <span className="rounded-md border border-brand/30 bg-brand/10 px-2 py-1 text-brand">
                  import payments
                </span>
                <span className="text-faint">✕</span>
                <span className="rounded-md border border-dashed border-line-2 px-2 py-1 text-faint line-through">
                  payments.legacy
                </span>
              </div>
              <div className="absolute inset-x-4 bottom-4 flex items-center justify-between rounded-md border border-line bg-panel/70 px-2.5 py-1.5 font-mono text-[10px]">
                <span className="text-muted">AST reachability</span>
                <span className="text-warn">0 references</span>
              </div>
            </div>
            <div className="p-6">
              <Eyebrow className="mb-2">Drill 02</Eyebrow>
              <h3 className="text-[17px] font-medium">The package is unused</h3>
              <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                An AST reachability check plus a green suite. It proposes removal for
                approval instead of keeping a dead dependency alive.
              </p>
            </div>
          </Panel>
        </Reveal>

        <Reveal delay={0.12}>
          <Panel sheen className="h-full overflow-hidden">
            <div className="relative h-44 border-b border-line bg-canvas-2 p-4">
              <div className="rounded-lg border border-line bg-panel/80 p-3">
                <div className="flex items-center gap-2 font-mono text-[9.5px] tracking-[0.1em] text-bad uppercase">
                  <FileWarning className="size-3" /> Attempt 3 / 3
                </div>
                <div className="mt-2 space-y-1 font-mono text-[10px] text-faint">
                  <p>2.2.3 → 14 failed</p>
                  <p>2.1.0 → 14 failed</p>
                  <p className="text-bad/80">same signature twice</p>
                </div>
                <div className="mt-2.5 flex items-center gap-1.5 rounded border border-brand/25 bg-brand/10 px-2 py-1 font-mono text-[9.5px] text-brand">
                  <Lock className="size-3" /> paused for human
                </div>
              </div>
            </div>
            <div className="p-6">
              <Eyebrow className="mb-2">Drill 03</Eyebrow>
              <h3 className="text-[17px] font-medium">Unrecoverable conflict</h3>
              <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                The retry budget runs out. The agent stops, writes a handoff report and
                stays paused until a human answers the exact question.
              </p>
            </div>
          </Panel>
        </Reveal>
      </div>

      <Reveal>
        <div className="mt-4 grid gap-4 rounded-2xl border border-brand/20 bg-brand/[0.04] p-6 sm:grid-cols-[1fr_auto] sm:items-center">
          <div className="flex items-start gap-4">
            <span className="mt-1 grid size-9 shrink-0 place-items-center rounded-lg border border-brand/25 bg-brand/10 text-brand">
              <CircleSlash className="size-4" />
            </span>
            <div>
              <Eyebrow className="text-brand/80">The escalation rule</Eyebrow>
              <p className="mt-2 max-w-[70ch] text-[15px] leading-relaxed text-ink/90">
                Stop after <span className="text-brand">3 failed attempts</span>, or when
                the same error signature repeats <span className="text-brand">twice</span>.
                Never retry silently.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 font-mono text-[10px] tracking-[0.08em] text-faint uppercase sm:justify-end">
            <Timer className="size-3.5" />
            handoff within one screen
          </div>
        </div>
      </Reveal>
    </section>
  );
}

export function Capabilities() {
  return (
    <section id="capabilities" className="relative mx-auto max-w-[1180px] scroll-mt-24 px-5 py-20">
      <SectionHeading
        index="/ 03"
        label="TrueForge capability map"
        title={
          <>
            Six capabilities. <span className="text-faint">None of them decorative.</span>
          </>
        }
        copy="Each capability carries a real job in the run — and a specific way the agent fails without it. Tool approval is compulsory, so it sits at the centre of the flow."
      />

      <div className="mt-12 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {CAPABILITIES.map((cap, index) => (
          <Reveal key={cap.n} delay={index * 0.04}>
            <div className="group relative h-full overflow-hidden rounded-2xl border border-line bg-panel/60 p-6 transition-colors hover:border-brand/25">
              <div
                aria-hidden
                className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
                style={{
                  background:
                    "radial-gradient(320px circle at 50% 0%, rgba(255,154,92,.09), transparent 70%)",
                }}
              />
              <div className="relative">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] tracking-[0.14em] text-brand/70">
                    {cap.n}
                  </span>
                  {cap.compulsory && <Chip tone="brand">Compulsory</Chip>}
                </div>
                <h3 className="mt-5 text-[16px] font-medium">{cap.name}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{cap.where}</p>
                <div className="mt-4 rounded-lg border border-line bg-canvas/60 px-3 py-2">
                  <p className="font-mono text-[9px] tracking-[0.1em] text-faint uppercase">
                    Fails without it
                  </p>
                  <p className="mt-1 text-[12px] leading-relaxed text-ink/70">{cap.fails}</p>
                </div>
              </div>
            </div>
          </Reveal>
        ))}
      </div>
    </section>
  );
}

export function GatePreview() {
  return (
    <section id="gate" className="relative scroll-mt-24 overflow-hidden py-20">
      <div
        aria-hidden
        className="pointer-events-none absolute top-1/2 left-1/2 -z-10 size-[42rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand/8 blur-[140px]"
      />
      <div className="mx-auto max-w-[1180px] px-5">
        <SectionHeading
          index="/ 04"
          label="Human in the loop"
          title={
            <>
              One screen. <span className="text-brand">One decision.</span>
            </>
          }
          copy="The agent pauses before anything irreversible. You get the diff, the numbers and the risk in one card — and a report you can act on before your coffee cools."
        />

        <div className="mt-12 grid gap-4 lg:grid-cols-[1.05fr_0.95fr]">
          <Reveal>
            <SpotlightCard className="p-6 sm:p-7">
              <div className="flex items-center justify-between">
                <Chip tone="brand">
                  <StatusDot tone="brand" pulse />
                  Approval required
                </Chip>
                <span className="font-mono text-[10px] text-faint">run #482</span>
              </div>

              <h3 className="mt-6 text-[22px] leading-snug font-medium tracking-[-0.02em]">
                Patch <span className="font-mono text-[18px] text-brand">checkout/payments.py</span>{" "}
                and pin payments-sdk 3.0.0
              </h3>
              <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                Rename <span className="font-mono text-ink/80">charge()</span> →{" "}
                <span className="font-mono text-ink/80">create_charge()</span> at two call
                sites. The failure was a rename, not a downgrade.
              </p>

              <div className="mt-6 grid grid-cols-3 gap-px overflow-hidden rounded-xl border border-line bg-line">
                {[
                  ["Files", "2"],
                  ["Tests", "214 ✓"],
                  ["p95", "171 ms"],
                ].map(([label, value]) => (
                  <div key={label} className="bg-canvas-2 px-3 py-3">
                    <p className="font-mono text-[9px] tracking-[0.1em] text-faint uppercase">
                      {label}
                    </p>
                    <p className="mt-1 font-mono text-[13px] text-ink">{value}</p>
                  </div>
                ))}
              </div>

              <div className="mt-5 flex items-start gap-2 rounded-lg border border-warn/20 bg-warn/[0.06] px-3 py-2.5">
                <ShieldAlert className="mt-0.5 size-3.5 shrink-0 text-warn" />
                <p className="font-mono text-[10.5px] leading-relaxed text-warn/90">
                  Writes 2 files · updates the lockfile · opens PR #482
                </p>
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand px-4 text-[13px] font-medium text-[#1a0a02] transition-colors hover:bg-brand-2"
                >
                  <Check className="size-3.5" /> Approve &amp; open PR
                </button>
                <button
                  type="button"
                  className="inline-flex h-10 items-center gap-2 rounded-lg border border-line-2 px-4 text-[13px] text-muted transition-colors hover:text-ink"
                >
                  Send back to Bisect
                </button>
                <span className="ml-auto font-mono text-[10px] text-faint">
                  paused 00:00:48
                </span>
              </div>

              <div className="mt-5 flex items-center gap-2 border-t border-line pt-4 font-mono text-[10px] tracking-[0.06em] text-faint uppercase">
                <Lock className="size-3" />
                nothing is written until this returns
              </div>
            </SpotlightCard>
          </Reveal>

          <Reveal delay={0.08}>
            <Panel sheen className="h-full p-6 sm:p-7">
              <div className="flex items-center justify-between">
                <Eyebrow>Handoff report</Eyebrow>
                <Chip tone="ok">recovered</Chip>
              </div>
              <h3 className="mt-4 text-[19px] font-medium tracking-[-0.02em]">
                Patch the call site, keep 3.0.0
              </h3>
              <p className="mt-2 text-[13px] leading-relaxed text-muted">
                A minor bump renamed one method. Pinning 2.4.0 would work, but leaves the
                upgrade undone — the patch is two lines and faster.
              </p>

              <div className="mt-5 space-y-3">
                {[
                  { label: "What broke", value: "6 tests · AttributeError on Client.charge" },
                  { label: "What was tried", value: "3 pins, 1 patch, 1 alternative package" },
                  { label: "Winner", value: "3.0.0 + patch · 11.1s / 171ms / 100%" },
                  { label: "Next action", value: "Merge PR #482, watch p95 for 24h" },
                ].map((row) => (
                  <div key={row.label} className="border-t border-line pt-3">
                    <p className="font-mono text-[9px] tracking-[0.12em] text-faint uppercase">
                      {row.label}
                    </p>
                    <p className="mt-1 text-[12.5px] leading-relaxed text-ink/85">{row.value}</p>
                  </div>
                ))}
              </div>

              <div className="mt-5 flex items-center justify-between border-t border-line pt-4 font-mono text-[10px] text-faint">
                <span className="flex items-center gap-1.5">
                  <GitBranch className="size-3" /> deps/payments-sdk-3.0.0
                </span>
                <span>read time 1m 42s</span>
              </div>
            </Panel>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

export function Cta() {
  return (
    <section className="mx-auto max-w-[1180px] px-5 py-20">
      <div className="relative overflow-hidden rounded-3xl border border-line bg-panel/50 px-6 py-16 text-center sm:px-12">
        <div aria-hidden className="pointer-events-none absolute inset-0">
          <div className="absolute inset-0 hairline-grid opacity-40 [mask-image:radial-gradient(ellipse_60%_70%_at_50%_40%,black,transparent)]" />
          <div className="absolute -top-40 left-1/2 size-[36rem] -translate-x-1/2 rounded-full bg-brand/14 blur-[120px]" />
        </div>
        <div className="relative">
          <Chip tone="brand" className="mb-6">
            <StatusDot tone="brand" pulse /> live prototype
          </Chip>
          <h2 className="mx-auto max-w-2xl text-[clamp(30px,4.4vw,52px)] leading-[1.02] font-medium tracking-[-0.045em] text-balance">
            Watch it recover. Then watch it <span className="text-brand">stop.</span>
          </h2>
          <p className="mx-auto mt-5 max-w-xl text-[14.5px] leading-relaxed text-muted">
            Three synthetic drills, one approval gate, one handoff report. No paid keys,
            no real repositories touched.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/console"
              className="group inline-flex h-11 items-center gap-2 rounded-xl bg-brand px-5 text-[14px] font-medium text-[#1a0a02] shadow-[0_0_50px_-12px_rgba(255,154,92,0.7)] transition-colors hover:bg-brand-2"
            >
              Open the console
              <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
            <span className="font-mono text-[10px] tracking-[0.1em] text-faint uppercase">
              synthetic data only
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto grid max-w-[1180px] gap-10 px-5 py-14 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-[15px] font-medium tracking-[-0.01em]">
            Package<span className="text-brand">Patrol</span>
          </p>
          <p className="mt-3 max-w-[30ch] text-[12.5px] leading-relaxed text-faint">
            A multi-agent team that fixes broken dependency upgrades by search, not by
            guessing.
          </p>
        </div>
        <div>
          <Eyebrow>Product</Eyebrow>
          <ul className="mt-4 space-y-2 text-[13px] text-muted">
            <li>
              <Link href="/console" className="hover:text-ink">
                Console
              </Link>
            </li>
            <li>
              <a href="#workflow" className="hover:text-ink">
                Workflow
              </a>
            </li>
            <li>
              <a href="#capabilities" className="hover:text-ink">
                Capability map
              </a>
            </li>
          </ul>
        </div>
        <div>
          <Eyebrow>Build</Eyebrow>
          <ul className="mt-4 space-y-2 text-[13px] text-muted">
            <li className="flex items-center gap-1.5">
              <GitBranch className="size-3 text-faint" /> Python Round 1
            </li>
            <li>GitHub MCP</li>
            <li>Registry MCP (synthetic)</li>
          </ul>
        </div>
        <div>
          <Eyebrow>Compliance</Eyebrow>
          <ul className="mt-4 space-y-2 text-[13px] text-muted">
            <li>5+ steps · 2+ tools</li>
            <li>Approval before irreversible</li>
            <li>No committed keys</li>
          </ul>
        </div>
      </div>
      <div className="mx-auto flex max-w-[1180px] flex-col gap-2 border-t border-line px-5 py-6 font-mono text-[10px] tracking-[0.08em] text-faint uppercase sm:flex-row sm:items-center sm:justify-between">
        <span>Code Relay 5.0 · Web2 · Agentic AI &amp; Automation</span>
        <span>Built on TrueForge</span>
      </div>
    </footer>
  );
}

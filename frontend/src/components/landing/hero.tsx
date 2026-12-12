import Link from "next/link";
import { ArrowRight, ShieldCheck, Terminal } from "lucide-react";

import { HeroScene } from "@/components/landing/hero-scene";
import { Chip, Eyebrow, Marquee, StatusDot } from "@/components/ui/kit";

const ticker = [
  "TRIAGE · API RENAME · 0.94",
  "DETONATION · 0 CANARY READS",
  "BISECT · 2.4.0 LAST GOOD",
  "BENCHMARK · 171MS P95",
  "GATE · HUMAN APPROVAL",
  "REPORT · 2M 14S",
  "MEMORY · SIGNATURE STORED",
  "BUDGET · 3 ATTEMPTS",
];

export function Hero() {
  return (
    <section className="relative isolate overflow-hidden pt-28 pb-0">
      <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute inset-0 hairline-grid [mask-image:radial-gradient(ellipse_75%_60%_at_50%_35%,black,transparent)] opacity-70" />
        <div className="absolute top-[-18rem] left-[8%] size-[42rem] rounded-full bg-brand/18 blur-[130px] motion-safe:animate-aurora-a" />
        <div className="absolute top-[-8rem] right-[2%] size-[34rem] rounded-full bg-brand-deep/14 blur-[140px] motion-safe:animate-aurora-b" />
        <div className="absolute inset-x-0 bottom-0 h-64 bg-gradient-to-b from-transparent to-canvas" />
      </div>

      <div className="mx-auto grid max-w-[1180px] items-center gap-6 px-5 lg:grid-cols-[1.02fr_0.98fr]">
        <div className="relative z-10 pb-10">
          <div className="mb-7 flex flex-wrap items-center gap-2">
            <Chip tone="brand">
              <StatusDot tone="brand" pulse />
              Code Relay 5.0
            </Chip>
            <Chip>Web2 · Agentic AI</Chip>
            <Chip tone="ok">TrueForge 6 / 6</Chip>
          </div>

          <h1 className="text-[clamp(40px,5.6vw,72px)] leading-[0.97] font-medium tracking-[-0.045em] text-balance">
            Repairs by <span className="text-brand">search</span>,
            <br />
            not by guessing.
          </h1>

          <p className="mt-6 max-w-[46ch] text-[16px] leading-relaxed text-muted">
            Package Patrol is a multi-agent team that repairs dependency upgrades which
            break your build. It checks whether the new package is safe, bisects to the
            last working version, benchmarks the alternatives — and when it cannot
            recover, it stops and asks a human with a full report.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/console"
              className="group inline-flex h-11 items-center gap-2 rounded-xl bg-brand px-5 text-[14px] font-medium text-[#1a0a02] shadow-[0_0_50px_-12px_rgba(255,154,92,0.7)] transition-colors hover:bg-brand-2"
            >
              <Terminal className="size-4" />
              Run the console
              <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
            <a
              href="#workflow"
              className="inline-flex h-11 items-center gap-2 rounded-xl border border-line-2 bg-tint px-5 text-[14px] text-muted transition-colors hover:border-brand/30 hover:text-ink"
            >
              See the 7 steps
            </a>
          </div>

          <div className="mt-9 flex flex-wrap items-center gap-x-5 gap-y-2 font-mono text-[10.5px] tracking-[0.09em] text-faint uppercase">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="size-3.5 text-brand/70" /> 4 sub-agents
            </span>
            <span className="h-3 w-px bg-line-2" />
            <span>7 steps · 4 tools</span>
            <span className="h-3 w-px bg-line-2" />
            <span>3-attempt budget</span>
            <span className="h-3 w-px bg-line-2" />
            <span>&lt; 2 min handoff</span>
          </div>
        </div>

        <div className="relative -mr-6 h-[440px] sm:h-[500px] lg:h-[600px]">
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0 z-10"
            style={{
              background:
                "radial-gradient(circle at 52% 48%, transparent 32%, var(--hero-fade) 62%, var(--hero-edge) 84%)",
            }}
          />
          <div className="absolute inset-0">
            <HeroScene className="h-full w-full" />
          </div>

          <div className="pointer-events-none absolute inset-0 z-20">
            <div className="absolute top-[13%] left-[2%] flex items-center gap-2 rounded-lg border border-line bg-canvas/70 px-3 py-2 font-mono text-[10px] tracking-[0.08em] text-muted uppercase backdrop-blur-md motion-safe:animate-float">
              <StatusDot tone="ok" />
              Detonation · clean
            </div>
            <div
              className="absolute top-[9%] right-[6%] rounded-lg border border-line bg-canvas/70 px-3 py-2 font-mono text-[10px] tracking-[0.08em] text-muted uppercase backdrop-blur-md motion-safe:animate-float"
              style={{ animationDelay: "-4s" }}
            >
              Attempts <span className="text-ink">2</span> / 3
            </div>
            <div className="absolute bottom-[16%] left-[4%] w-[190px] rounded-xl border border-line bg-canvas/75 p-3 backdrop-blur-md motion-safe:animate-float" style={{ animationDelay: "-2.5s" }}>
              <Eyebrow className="text-[9px]">Live trace</Eyebrow>
              <div className="mt-2 space-y-1.5 font-mono text-[10px] leading-relaxed">
                <p className="text-muted">
                  <span className="text-brand">triage</span> api rename
                </p>
                <p className="text-muted">
                  <span className="text-brand">bisect</span> 2.4.0 last good
                </p>
                <p className="text-ink">
                  <span className="text-ok">tests</span> 214 passed
                </p>
              </div>
            </div>
            <div className="absolute right-[4%] bottom-[22%] flex items-center gap-2 rounded-lg border border-brand/30 bg-brand/10 px-3 py-2 font-mono text-[10px] tracking-[0.08em] text-brand uppercase backdrop-blur-md motion-safe:animate-float" style={{ animationDelay: "-6s" }}>
              <span className="relative flex size-1.5">
                <span className="absolute inset-0 rounded-full bg-brand opacity-70 animate-halo" />
                <span className="relative size-1.5 rounded-full bg-brand" />
              </span>
              Approval required
            </div>
          </div>
        </div>
      </div>

      <div className="relative z-10 mt-4 border-y border-line bg-canvas-2/60 py-3">
        <Marquee className="[mask-image:linear-gradient(to_right,transparent,black_8%,black_92%,transparent)]">
          {ticker.map((item) => (
            <span
              key={item}
              className="flex shrink-0 items-center gap-3 font-mono text-[10px] tracking-[0.16em] text-faint uppercase"
            >
              <span className="size-1 rounded-full bg-brand/60" />
              {item}
            </span>
          ))}
        </Marquee>
      </div>
    </section>
  );
}

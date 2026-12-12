import type { ReactNode } from "react";
import Link from "next/link";

import { cn } from "@/lib/utils";

export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="group inline-flex items-center gap-2.5">
      <span className="relative grid size-8 place-items-center overflow-hidden rounded-[10px] border border-brand/30 bg-gradient-to-br from-brand/25 to-brand-deep/10">
        <svg viewBox="0 0 24 24" className="size-4 text-brand" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M12 2.8 20 7v10l-8 4.2L4 17V7l8-4.2Z" />
          <path d="m4.4 7.2 7.6 4 7.6-4M12 11.2v10" opacity=".55" />
        </svg>
        <span className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_30%_10%,rgba(255,178,122,.5),transparent_60%)]" />
      </span>
      {!compact && (
        <span className="text-[15px] font-medium tracking-[-0.01em]">
          Package<span className="text-brand">Patrol</span>
        </span>
      )}
    </Link>
  );
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 font-mono text-[10.5px] font-medium tracking-[0.18em] text-faint uppercase",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Panel({
  children,
  className,
  sheen = false,
}: {
  children: ReactNode;
  className?: string;
  sheen?: boolean;
}) {
  return (
    <div
      className={cn(
        "relative rounded-2xl border border-line bg-panel/70 backdrop-blur-sm",
        sheen && "card-sheen",
        className,
      )}
    >
      {children}
    </div>
  );
}

const chipTone = {
  neutral: "border-line-2 bg-tint text-muted",
  brand: "border-brand/25 bg-brand/10 text-brand",
  ok: "border-ok/25 bg-ok/10 text-ok",
  warn: "border-warn/25 bg-warn/10 text-warn",
  bad: "border-bad/25 bg-bad/10 text-bad",
} as const;

export function Chip({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: keyof typeof chipTone;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[10px] tracking-[0.06em] uppercase",
        chipTone[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

const dotTone = {
  ok: "bg-ok",
  warn: "bg-warn",
  bad: "bg-bad",
  brand: "bg-brand",
  idle: "bg-faint",
} as const;

export function StatusDot({
  tone = "idle",
  pulse = false,
  className,
}: {
  tone?: keyof typeof dotTone;
  pulse?: boolean;
  className?: string;
}) {
  return (
    <span className={cn("relative inline-flex size-1.5", className)}>
      {pulse && (
        <span className={cn("absolute inset-0 rounded-full opacity-60", dotTone[tone], "animate-halo")} />
      )}
      <span className={cn("relative size-1.5 rounded-full", dotTone[tone])} />
    </span>
  );
}

export function Marquee({
  children,
  className,
  reverse = false,
}: {
  children: ReactNode;
  className?: string;
  reverse?: boolean;
}) {
  return (
    <div className={cn("group relative flex overflow-hidden", className)}>
      <div
        className={cn(
          "flex min-w-full shrink-0 animate-marquee items-center gap-10 group-hover:[animation-play-state:paused]",
          reverse && "[animation-direction:reverse]",
        )}
      >
        {children}
        {children}
      </div>
    </div>
  );
}

export function SectionHeading({
  index,
  label,
  title,
  copy,
  align = "left",
}: {
  index?: string;
  label: string;
  title: ReactNode;
  copy?: ReactNode;
  align?: "left" | "center";
}) {
  return (
    <div className={cn("max-w-3xl", align === "center" && "mx-auto text-center")}>
      <Eyebrow className="mb-5">
        {index && <span className="text-brand/80">{index}</span>}
        {index && <span className="h-px w-6 bg-line-2" />}
        {label}
      </Eyebrow>
      <h2 className="text-[clamp(30px,4vw,50px)] leading-[1.03] font-medium tracking-[-0.04em] text-balance">
        {title}
      </h2>
      {copy && <p className="mt-5 max-w-2xl text-[15.5px] leading-relaxed text-muted">{copy}</p>}
    </div>
  );
}

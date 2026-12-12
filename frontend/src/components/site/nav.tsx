import Link from "next/link";

import { Wordmark } from "@/components/ui/kit";

const links = [
  { href: "#workflow", label: "Workflow" },
  { href: "#drills", label: "Failure drills" },
  { href: "#capabilities", label: "Capabilities" },
  { href: "#gate", label: "Approval gate" },
];

export function SiteNav() {
  return (
    <div className="fixed inset-x-0 top-0 z-50">
      <div className="mx-auto max-w-[1180px] px-4 pt-3">
        <nav className="flex h-14 items-center justify-between rounded-xl border border-line bg-canvas/70 px-4 backdrop-blur-xl">
          <Wordmark />
          <div className="hidden items-center gap-7 md:flex">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="font-mono text-[11px] tracking-[0.1em] text-muted uppercase transition-colors hover:text-ink"
              >
                {link.label}
              </a>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/console"
              className="group inline-flex h-9 items-center gap-2 rounded-lg bg-brand px-3.5 text-[13px] font-medium text-[#1a0a02] transition-colors hover:bg-brand-2"
            >
              Open console
              <svg viewBox="0 0 16 16" className="size-3.5 transition-transform group-hover:translate-x-0.5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M3 8h10M9 4l4 4-4 4" />
              </svg>
            </Link>
          </div>
        </nav>
      </div>
    </div>
  );
}

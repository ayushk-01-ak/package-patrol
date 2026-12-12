"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

import { cn } from "@/lib/utils";

export type Theme = "dark" | "light";

export const THEME_KEY = "pp-theme";

const options: { id: Theme; label: string; icon: typeof Moon }[] = [
  { id: "dark", label: "Dark", icon: Moon },
  { id: "light", label: "White", icon: Sun },
];

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("dark");

  useEffect(() => {
    const stored = window.localStorage.getItem(THEME_KEY);
    const initial: Theme =
      stored === "light" || document.documentElement.dataset.theme === "light"
        ? "light"
        : "dark";
    setTheme(initial);
    document.documentElement.dataset.theme = initial;
  }, []);

  const apply = (next: Theme) => {
    document.documentElement.dataset.theme = next;
    try {
      window.localStorage.setItem(THEME_KEY, next);
    } catch {
      /* storage can be blocked; the toggle still works for this session */
    }
    setTheme(next);
  };

  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className="inline-flex rounded-lg border border-line bg-canvas/60 p-1"
    >
      {options.map((option) => {
        const active = theme === option.id;
        const Icon = option.icon;
        return (
          <button
            key={option.id}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => apply(option.id)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-md px-3 font-mono text-[10px] tracking-[0.08em] uppercase transition-colors",
              active
                ? "bg-brand/15 text-brand"
                : "text-faint hover:bg-tint hover:text-muted",
            )}
          >
            <Icon className="size-3.5" />
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

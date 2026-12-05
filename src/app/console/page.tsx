import type { Metadata } from "next";

import { ConsoleApp } from "@/components/console/console-app";

export const metadata: Metadata = {
  title: "Console — Package Patrol",
  description:
    "Run the multi-agent dependency repair: triage, sandbox detonation, version bisect, benchmarks and human approval.",
};

export default function ConsolePage() {
  return <ConsoleApp />;
}

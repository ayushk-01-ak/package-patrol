import type { Metadata } from "next";

import { BackendConsole } from "@/components/console/backend-console";

export const metadata: Metadata = {
  title: "Console — Package Patrol",
  description:
    "Run the multi-agent dependency repair: triage, sandbox detonation, version bisect, benchmarks and human approval.",
};

export default function ConsolePage() {
  return <BackendConsole />;
}

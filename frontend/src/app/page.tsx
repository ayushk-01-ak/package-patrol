import { Hero } from "@/components/landing/hero";
import {
  Capabilities,
  Cta,
  Drills,
  Footer,
  GatePreview,
  StatsBand,
  Workflow,
} from "@/components/landing/sections";
import { SiteNav } from "@/components/site/nav";

export default function HomePage() {
  return (
    <>
      <SiteNav />
      <main>
        <Hero />
        <StatsBand />
        <Workflow />
        <Drills />
        <Capabilities />
        <GatePreview />
        <Cta />
      </main>
      <Footer />
    </>
  );
}

import type { Metadata } from "next";
import { Geist, JetBrains_Mono } from "next/font/google";
import Script from "next/script";

import "./globals.css";

const geistSans = Geist({
  subsets: ["latin"],
  variable: "--font-geist-sans",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
});

export const metadata: Metadata = {
  title: "Package Patrol — dependency repairs by search, not guessing",
  description:
    "A multi-agent team that fixes broken dependency upgrades: triage, sandbox detonation, version bisect, benchmarks, and a human approval gate when it cannot recover.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${jetbrainsMono.variable}`}
    >
      <head>
        <Script id="theme-init" strategy="beforeInteractive">
          {`try{var t=localStorage.getItem("pp-theme");document.documentElement.dataset.theme=t==="light"?"light":"dark"}catch(e){}`}
        </Script>
      </head>
      <body className="grain bg-canvas text-ink antialiased">{children}</body>
    </html>
  );
}

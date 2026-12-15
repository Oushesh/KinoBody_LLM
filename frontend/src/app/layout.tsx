import type { Metadata } from "next";
import Link from "next/link";
import { Microscope } from "lucide-react";
import "./globals.css";

export const metadata: Metadata = {
  title: "KinoBody LLM — Longevity Video Evidence Verifier",
  description:
    "Transcribe longevity videos and grade scientific claims across 7 evidence-based categories.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen antialiased">
        <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#090c12]/90 backdrop-blur">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
            <Link href="/" className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
                <Microscope className="h-4 w-4" />
              </div>
              <div>
                <span className="text-sm font-semibold tracking-tight text-white">
                  KinoBody LLM
                </span>
                <span className="ml-2 hidden rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-400 sm:inline">
                  7-Category Longevity Verifier
                </span>
              </div>
            </Link>
            <div className="text-xs text-slate-400">
              Educational research tool — not medical advice
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
      </body>
    </html>
  );
}

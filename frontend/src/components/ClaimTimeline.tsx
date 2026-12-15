"use client";

import { formatDuration } from "@/lib/api";
import type { ClaimItem } from "@/lib/types";

interface ClaimTimelineProps {
  durationSec: number;
  claims: ClaimItem[];
  activeClaimId: string | null;
  onSelectClaim: (claim: ClaimItem) => void;
}

function markerColor(verdict: string): string {
  switch (verdict) {
    case "strongly_supported":
      return "bg-emerald-400 ring-emerald-400/30";
    case "promising_early":
      return "bg-sky-400 ring-sky-400/30";
    case "overstated":
      return "bg-amber-400 ring-amber-400/30";
    case "contradicted":
    case "weak_unsubstantiated":
      return "bg-rose-400 ring-rose-400/30";
    default:
      return "bg-slate-400 ring-slate-400/30";
  }
}

export function ClaimTimeline({
  durationSec,
  claims,
  activeClaimId,
  onSelectClaim,
}: ClaimTimelineProps) {
  if (!claims.length) return null;

  const maxSec = Math.max(
    durationSec || 0,
    ...claims.map((c) => c.end_sec || c.start_sec + 10),
    60
  );

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
        <span className="font-medium text-slate-200">Interactive Claim Timeline</span>
        <span>Click a marker to jump to that claim</span>
      </div>
      <div className="relative h-8 flex items-center">
        <div className="h-1.5 w-full rounded-full bg-slate-800" />
        {claims.map((claim) => {
          const leftPct = Math.min(98, Math.max(2, (claim.start_sec / maxSec) * 100));
          const isActive = claim.id === activeClaimId;
          return (
            <button
              key={claim.id}
              type="button"
              onClick={() => onSelectClaim(claim)}
              style={{ left: `${leftPct}%` }}
              title={`[${formatDuration(claim.start_sec)}] ${claim.claim_text}`}
              className={`absolute -translate-x-1/2 rounded-full transition-transform ${
                isActive ? "z-20 h-4 w-4 scale-125 ring-4" : "z-10 h-3 w-3 hover:scale-125 ring-2"
              } ${markerColor(claim.verdict)}`}
            />
          );
        })}
      </div>
      <div className="mt-1 flex justify-between text-[10px] text-slate-500">
        <span>0:00</span>
        <span>{formatDuration(Math.floor(maxSec / 2))}</span>
        <span>{formatDuration(maxSec)}</span>
      </div>
    </div>
  );
}

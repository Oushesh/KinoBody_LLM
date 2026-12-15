"use client";

import Link from "next/link";
import { AlertTriangle, Clock, Play, Trash2 } from "lucide-react";
import { formatDuration } from "@/lib/api";
import type { VideoSummary } from "@/lib/types";

interface VideoCardProps {
  video: VideoSummary;
  onDelete: (id: string) => void;
}

function scoreColor(score: number | null): string {
  if (score === null) return "border-slate-700 bg-slate-800/80 text-slate-300";
  if (score >= 75) return "border-emerald-500/40 bg-emerald-500/15 text-emerald-300";
  if (score >= 50) return "border-amber-500/40 bg-amber-500/15 text-amber-300";
  return "border-rose-500/40 bg-rose-500/15 text-rose-300";
}

export function VideoCard({ video, onDelete }: VideoCardProps) {
  const supported =
    (video.claim_counts["strongly_supported"] || 0) +
    (video.claim_counts["promising_early"] || 0);
  const overstated = video.claim_counts["overstated"] || 0;
  const weak =
    (video.claim_counts["weak_unsubstantiated"] || 0) +
    (video.claim_counts["contradicted"] || 0);

  return (
    <div className="group relative flex flex-col overflow-hidden rounded-xl border border-slate-800 bg-slate-900/60 transition hover:border-slate-700 hover:bg-slate-900">
      <Link href={`/videos/${video.id}`} className="relative block aspect-video bg-slate-950">
        {video.thumbnail_url ? (
          <img
            src={video.thumbnail_url}
            alt={video.title}
            className="h-full w-full object-cover opacity-90 transition group-hover:scale-[1.02] group-hover:opacity-100"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-slate-600">
            <Play className="h-10 w-10" />
          </div>
        )}

        <div className="absolute inset-0 flex items-center justify-center bg-black/25 opacity-0 transition group-hover:opacity-100">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/90 text-slate-950 shadow-lg">
            <Play className="h-5 w-5 fill-current pl-0.5" />
          </div>
        </div>

        {video.duration_sec > 0 && (
          <span className="absolute bottom-2 right-2 flex items-center gap-1 rounded bg-black/80 px-1.5 py-0.5 text-[11px] font-medium text-slate-200">
            <Clock className="h-3 w-3" />
            {formatDuration(video.duration_sec)}
          </span>
        )}

        <span
          className={`absolute left-2 top-2 rounded-lg border px-2 py-1 text-xs font-semibold backdrop-blur ${scoreColor(
            video.overall_score
          )}`}
        >
          {video.status === "completed"
            ? video.overall_score !== null
              ? `Score ${Math.round(video.overall_score)}/100`
              : "No claims"
            : video.status.toUpperCase()}
        </span>
      </Link>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div>
          <Link
            href={`/videos/${video.id}`}
            className="line-clamp-2 text-sm font-semibold text-white transition hover:text-emerald-400"
          >
            {video.title}
          </Link>
          <p className="mt-1 text-xs text-slate-400">{video.channel || "YouTube"}</p>
        </div>

        <div className="mt-4 space-y-2">
          {video.total_claims > 0 && (
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-emerald-300">
                {supported} supported
              </span>
              <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-amber-300">
                {overstated} overstated
              </span>
              <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-rose-300">
                {weak} weak
              </span>
            </div>
          )}

          {video.summary_flags.length > 0 && (
            <div className="flex items-start gap-1.5 text-[11px] text-amber-300/90">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span className="line-clamp-1">{video.summary_flags[0]}</span>
            </div>
          )}

          <div className="flex items-center justify-between pt-1 text-[11px] text-slate-500">
            <span>{video.total_claims} claims checked</span>
            <button
              type="button"
              onClick={() => onDelete(video.id)}
              className="rounded p-1 text-slate-500 transition hover:bg-rose-500/10 hover:text-rose-400"
              title="Delete video"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

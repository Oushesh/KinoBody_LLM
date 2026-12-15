"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  Play,
} from "lucide-react";
import { ClaimTimeline } from "@/components/ClaimTimeline";
import { Scorecard7 } from "@/components/Scorecard7";
import { formatDuration, getVideo, subscribeToJobEvents } from "@/lib/api";
import type { ClaimItem, VideoDetail } from "@/lib/types";

function verdictBadge(verdict: string): string {
  switch (verdict) {
    case "strongly_supported":
      return "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30";
    case "promising_early":
      return "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30";
    case "overstated":
      return "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30";
    case "contradicted":
    case "weak_unsubstantiated":
      return "bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/30";
    default:
      return "bg-slate-800 text-slate-300 ring-1 ring-slate-700";
  }
}

export default function VideoInspectorPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const [video, setVideo] = useState<VideoDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeClaimId, setActiveClaimId] = useState<string | null>(null);
  const [verdictFilter, setVerdictFilter] = useState<string>("all");
  const iframeRef = useRef<HTMLIFrameElement | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await getVideo(id);
      setVideo(data);
      if (data.claims.length > 0) {
        setActiveClaimId((prev) => prev ?? data.claims[0].id);
      }
      if (data.latest_job && !["completed", "failed"].includes(data.latest_job.status)) {
        subscribeToJobEvents(data.latest_job.id, (ev) => {
          if (ev.status === "completed" || ev.status === "failed") {
            void getVideo(id).then(setVideo);
          }
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load video.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  function seekTo(seconds: number) {
    if (!iframeRef.current?.contentWindow) return;
    iframeRef.current.contentWindow.postMessage(
      JSON.stringify({ event: "command", func: "seekTo", args: [seconds, true] }),
      "*"
    );
    iframeRef.current.contentWindow.postMessage(
      JSON.stringify({ event: "command", func: "playVideo", args: [] }),
      "*"
    );
  }

  function handleSelectClaim(claim: ClaimItem) {
    setActiveClaimId(claim.id);
    seekTo(claim.start_sec);
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24 text-sm text-slate-400">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        Loading video scorecard...
      </div>
    );
  }

  if (error || !video) {
    return (
      <div className="space-y-4 py-12 text-center">
        <p className="text-sm text-rose-400">{error || "Video not found."}</p>
        <Link href="/" className="inline-flex items-center gap-1.5 text-xs text-emerald-400">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Dashboard
        </Link>
      </div>
    );
  }

  const filteredClaims =
    verdictFilter === "all"
      ? video.claims
      : video.claims.filter((c) => c.verdict === verdictFilter);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Library
        </Link>
        <a
          href={video.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-xs text-slate-400 transition hover:text-emerald-400"
        >
          Open Original Video
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      {/* Split-Pane Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Sticky Pane: Video Player + Timeline + Summary */}
        <div className="space-y-4 lg:col-span-5 lg:sticky lg:top-20 lg:self-start">
          <div className="overflow-hidden rounded-2xl border border-slate-800 bg-black shadow-xl">
            {video.platform === "youtube" && video.external_id ? (
              <iframe
                ref={iframeRef}
                src={`https://www.youtube.com/embed/${video.external_id}?enablejsapi=1&rel=0`}
                title={video.title}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
                className="aspect-video w-full"
              />
            ) : (
              <div className="flex aspect-video flex-col items-center justify-center gap-2 bg-slate-950 p-6 text-center">
                <p className="text-sm text-slate-300">Embedded player unavailable for this source</p>
                <a
                  href={video.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950"
                >
                  Watch Source Video
                </a>
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h1 className="text-base font-semibold text-white">{video.title}</h1>
                <p className="mt-1 text-xs text-slate-400">
                  {video.channel}
                  {video.transcript_source ? ` · Transcript: ${video.transcript_source}` : ""}
                </p>
              </div>
              {video.overall_score !== null && (
                <div className="shrink-0 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-center">
                  <div className="text-lg font-bold text-emerald-300">
                    {Math.round(video.overall_score)}
                  </div>
                  <div className="text-[10px] uppercase tracking-wider text-emerald-400/80">
                    Score
                  </div>
                </div>
              )}
            </div>

            {video.summary_flags.length > 0 && (
              <div className="mt-3 space-y-1.5 border-t border-slate-800 pt-3">
                {video.summary_flags.map((flag, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-amber-300">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{flag}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <ClaimTimeline
            durationSec={video.duration_sec}
            claims={video.claims}
            activeClaimId={activeClaimId}
            onSelectClaim={handleSelectClaim}
          />
        </div>

        {/* Right Pane: Claims & 7-Category Scorecards */}
        <div className="space-y-4 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-white">
              Extracted Claims ({filteredClaims.length})
            </h2>
            <div className="flex flex-wrap gap-1.5 text-xs">
              {[
                { key: "all", label: "All" },
                { key: "strongly_supported", label: "Supported" },
                { key: "promising_early", label: "Promising" },
                { key: "overstated", label: "Overstated" },
                { key: "weak_unsubstantiated", label: "Weak" },
              ].map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setVerdictFilter(tab.key)}
                  className={`rounded-lg px-2.5 py-1 transition ${
                    verdictFilter === tab.key
                      ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40"
                      : "bg-slate-900 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {video.status !== "completed" ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-center text-sm text-slate-300">
              <Loader2 className="mx-auto mb-2 h-5 w-5 animate-spin text-emerald-400" />
              {video.latest_job?.current_stage || "Analysis in progress..."}
            </div>
          ) : filteredClaims.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-center text-sm text-slate-400">
              No claims match this filter.
            </div>
          ) : (
            <div className="space-y-3">
              {filteredClaims.map((claim) => {
                const isOpen = activeClaimId === claim.id;
                return (
                  <div
                    key={claim.id}
                    className={`rounded-xl border p-4 transition ${
                      isOpen
                        ? "border-emerald-500/40 bg-slate-900/90"
                        : "border-slate-800 bg-slate-900/50 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleSelectClaim(claim)}
                            className="inline-flex items-center gap-1 rounded-md bg-slate-800 px-2 py-0.5 text-xs font-mono text-emerald-300 transition hover:bg-emerald-500/20"
                          >
                            <Play className="h-3 w-3 fill-current" />
                            {formatDuration(claim.start_sec)}
                          </button>
                          <span
                            className={`rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${verdictBadge(
                              claim.verdict
                            )}`}
                          >
                            {claim.verdict.replaceAll("_", " ")}
                          </span>
                          <span className="text-[11px] text-slate-400">
                            Evidence {Math.round(claim.evidence_score)} · Framing{" "}
                            {Math.round(claim.creator_accuracy_score)}
                          </span>
                        </div>

                        <p className="text-sm font-medium text-white">{claim.claim_text}</p>
                        {claim.exact_quote && (
                          <p className="text-xs italic text-slate-400">
                            &ldquo;{claim.exact_quote}&rdquo;
                          </p>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={() => setActiveClaimId(isOpen ? null : claim.id)}
                        className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-white"
                      >
                        {isOpen ? (
                          <ChevronUp className="h-4 w-4" />
                        ) : (
                          <ChevronDown className="h-4 w-4" />
                        )}
                      </button>
                    </div>

                    {isOpen && <Scorecard7 claim={claim} />}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

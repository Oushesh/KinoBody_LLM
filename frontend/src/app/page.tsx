"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, Loader2, Search, Sparkles, Youtube } from "lucide-react";
import { VideoCard } from "@/components/VideoCard";
import {
  deleteVideo,
  fetchHealth,
  listVideos,
  submitVideo,
  subscribeToJobEvents,
} from "@/lib/api";
import type { HealthInfo, JobEvent, VideoSummary } from "@/lib/types";

export default function DashboardPage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [search, setSearch] = useState("");
  const [videos, setVideos] = useState<VideoSummary[]>([]);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeJob, setActiveJob] = useState<JobEvent | null>(null);

  const loadVideos = useCallback(async (q?: string) => {
    try {
      const data = await listVideos(q);
      setVideos(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect to FastAPI backend.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadVideos();
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, [loadVideos]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;
    setError(null);
    setSubmitting(true);
    try {
      const { video_id, job_id } = await submitVideo(url.trim());
      setUrl("");
      setActiveJob({
        job_id,
        video_id,
        status: "queued",
        stage: "Starting analysis pipeline...",
        progress_pct: 5,
        error_message: null,
      });
      await loadVideos(search);

      subscribeToJobEvents(
        job_id,
        (ev) => {
          setActiveJob(ev);
          if (ev.status === "completed") {
            void loadVideos(search);
            router.push(`/videos/${video_id}`);
          } else if (ev.status === "failed") {
            setError(ev.error_message || "Video analysis failed.");
            void loadVideos(search);
          }
        },
        () => {
          void loadVideos(search);
        }
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit video URL.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteVideo(id);
      setVideos((prev) => prev.filter((v) => v.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete video.");
    }
  }

  return (
    <div className="space-y-8">
      {/* Hero & URL Submitter */}
      <section className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900/90 via-slate-900/60 to-emerald-950/30 p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Longevity Video Evidence Dashboard
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-slate-400">
              Paste a YouTube or health video URL to transcribe claims, cross-check against PubMed,
              OpenAlex &amp; Semantic Scholar, and score them across all 7 scientific categories.
            </p>
          </div>
          {health && (
            <div className="flex flex-wrap gap-2 text-[11px]">
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 ${
                  health.gemini_configured
                    ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                    : "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30"
                }`}
              >
                <Sparkles className="h-3 w-3" />
                {health.gemini_configured
                  ? `Gemini Ready (${health.gemini_model})`
                  : "Set GEMINI_API_KEY in backend/.env"}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-800 px-2.5 py-1 text-slate-300">
                Rust Fallback: {health.rust_transcriber_available ? "Built" : "Optional"}
              </span>
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Youtube className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.youtube.com/watch?v=..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 py-3 pl-10 pr-4 text-sm text-white placeholder-slate-500 outline-none transition focus:border-emerald-500"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-6 py-3 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Submitting...
              </>
            ) : (
              "Analyze Video"
            )}
          </button>
        </form>

        {/* Live SSE Job Progress */}
        {activeJob && (
          <div className="mt-5 rounded-xl border border-slate-800 bg-slate-950/80 p-4">
            <div className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-2 font-medium text-slate-200">
                {activeJob.status === "completed" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : activeJob.status === "failed" ? (
                  <AlertCircle className="h-4 w-4 text-rose-400" />
                ) : (
                  <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />
                )}
                {activeJob.stage}
              </span>
              <span className="text-slate-400">{activeJob.progress_pct}%</span>
            </div>
            <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className={`h-full transition-all duration-300 ${
                  activeJob.status === "failed" ? "bg-rose-500" : "bg-emerald-500"
                }`}
                style={{ width: `${activeJob.progress_pct}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </section>

      {/* Video Library Grid */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-white">
            Analyzed Videos ({videos.length})
          </h2>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                void loadVideos(e.target.value);
              }}
              placeholder="Filter by title or channel..."
              className="w-full rounded-lg border border-slate-800 bg-slate-900/70 py-2 pl-9 pr-3 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-slate-700"
            />
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-16 text-sm text-slate-400">
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Loading video library...
          </div>
        ) : videos.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-800 py-16 text-center">
            <p className="text-sm font-medium text-slate-300">No videos analyzed yet</p>
            <p className="mt-1 text-xs text-slate-500">
              Paste a YouTube longevity video URL above to generate your first 7-category report.
            </p>
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {videos.map((v) => (
              <VideoCard key={v.id} video={v} onDelete={handleDelete} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

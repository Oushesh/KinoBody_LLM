import type { HealthInfo, JobEvent, VideoDetail, VideoSummary } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) message = err.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthInfo> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  return handleJson<HealthInfo>(res);
}

export async function listVideos(search?: string): Promise<VideoSummary[]> {
  const qs = search ? `?search=${encodeURIComponent(search)}` : "";
  const res = await fetch(`${API_BASE}/api/videos${qs}`, { cache: "no-store" });
  return handleJson<VideoSummary[]>(res);
}

export async function getVideo(videoId: string): Promise<VideoDetail> {
  const res = await fetch(`${API_BASE}/api/videos/${videoId}`, { cache: "no-store" });
  return handleJson<VideoDetail>(res);
}

export async function submitVideo(url: string): Promise<{ video_id: string; job_id: string }> {
  const res = await fetch(`${API_BASE}/api/videos`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  return handleJson<{ video_id: string; job_id: string }>(res);
}

export async function deleteVideo(videoId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/videos/${videoId}`, { method: "DELETE" });
  if (!res.ok) {
    throw new Error(`Failed to delete video (${res.status})`);
  }
}

export function subscribeToJobEvents(
  jobId: string,
  onEvent: (ev: JobEvent) => void,
  onError?: () => void
): () => void {
  const es = new EventSource(`${API_BASE}/api/jobs/${jobId}/events`);
  es.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data) as JobEvent;
      onEvent(parsed);
      if (parsed.status === "completed" || parsed.status === "failed") {
        es.close();
      }
    } catch {
      // ignore heartbeat/malformed chunks
    }
  };
  es.onerror = () => {
    onError?.();
    es.close();
  };
  return () => es.close();
}

export function formatDuration(seconds: number): string {
  if (!seconds || seconds <= 0) return "--:--";
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

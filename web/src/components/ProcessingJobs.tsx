"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { listRememberJobs, type RememberJob } from "@/lib/api";

type ProcessingJobsProps = {
  onJobsSettled?: () => void;
};

const POLL_INTERVAL_MS = 4000;

function statusLabel(status: RememberJob["status"]) {
  if (status === "pending") return "Queued";
  if (status === "processing") return "Processing";
  return status;
}

function formatRelativeTime(iso: string) {
  const diffMs = Date.now() - new Date(iso).getTime();
  const seconds = Math.max(0, Math.floor(diffMs / 1000));
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  return `${hours}h ago`;
}

function truncateUrl(url: string, max = 72) {
  if (url.length <= max) return url;
  return `${url.slice(0, max - 1)}…`;
}

export function ProcessingJobs({ onJobsSettled }: ProcessingJobsProps) {
  const [jobs, setJobs] = useState<RememberJob[]>([]);
  const [loading, setLoading] = useState(true);
  const hadActiveJobsRef = useRef(false);

  const fetchJobs = useCallback(async () => {
    try {
      const active = await listRememberJobs();
      setJobs(active);

      if (hadActiveJobsRef.current && active.length === 0) {
        onJobsSettled?.();
      }
      hadActiveJobsRef.current = active.length > 0;
    } catch {
      // Ignore transient errors during polling.
    } finally {
      setLoading(false);
    }
  }, [onJobsSettled]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  useEffect(() => {
    if (jobs.length === 0) return;

    const interval = window.setInterval(fetchJobs, POLL_INTERVAL_MS);
    return () => window.clearInterval(interval);
  }, [jobs.length, fetchJobs]);

  if (loading || jobs.length === 0) {
    return null;
  }

  return (
    <section className="mb-6 rounded-2xl border border-border bg-surface p-5">
      <div className="flex items-center gap-2">
        <span className="relative flex h-2.5 w-2.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-wine/60 opacity-75" />
          <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-wine" />
        </span>
        <h2 className="text-sm font-medium text-foreground">
          Processing {jobs.length} {jobs.length === 1 ? "job" : "jobs"}
        </h2>
      </div>
      <ul className="mt-4 space-y-3">
        {jobs.map((job) => (
          <li
            key={job.id}
            className="rounded-lg border border-border bg-surface-elevated px-4 py-3"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0 flex-1">
                <p className="truncate font-mono text-xs text-foreground" title={job.url}>
                  {truncateUrl(job.url)}
                </p>
                <p className="mt-1 text-xs text-muted">
                  {job.app_name} · {formatRelativeTime(job.created_at)}
                </p>
              </div>
              <span
                className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  job.status === "processing"
                    ? "bg-wine/20 text-foreground"
                    : "bg-earth/20 text-muted"
                }`}
              >
                {statusLabel(job.status)}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

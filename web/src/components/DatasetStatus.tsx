"use client";

import { useState } from "react";
import { ApiError, regenerateDataset } from "@/lib/api";
import { useWorkspace } from "@/lib/useWorkspace";

export function DatasetStatus() {
  const { profile, status, error, refresh } = useWorkspace();
  const [regenerating, setRegenerating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function handleRegenerate() {
    const confirmed = window.confirm(
      "This permanently deletes your current Cognee memory and creates a new empty dataset. This cannot be undone. Continue?",
    );
    if (!confirmed) return;

    setRegenerating(true);
    setActionError(null);
    try {
      await regenerateDataset();
      await refresh();
    } catch (err) {
      setActionError(
        err instanceof ApiError ? err.message : "Failed to regenerate dataset",
      );
    } finally {
      setRegenerating(false);
    }
  }

  return (
    <div className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="text-sm uppercase tracking-[0.2em] text-muted">Your workspace</h2>
      <div className="mt-4 space-y-3 text-sm">
        <div>
          <p className="text-muted">Email</p>
          <p className="text-foreground">{profile?.email ?? "—"}</p>
        </div>
        <div>
          <p className="text-muted">Dataset</p>
          <p className="break-all font-mono text-xs text-foreground">
            {profile?.cognee_dataset_name ?? "Provisioning..."}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              status?.connected ? "bg-emerald-500" : "bg-wine"
            }`}
          />
          <span className="text-foreground">
            {status?.connected ? "Cognee connected" : "Cognee disconnected"}
          </span>
        </div>
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="text-sm font-medium text-foreground">Memory database</h3>
        <p className="mt-1 text-sm text-muted">
          Revoke your current Cognee dataset and start fresh with a new empty memory graph.
          All remembered content will be permanently deleted.
        </p>
        <button
          type="button"
          onClick={handleRegenerate}
          disabled={regenerating || !profile?.cognee_dataset_id}
          className="mt-4 rounded-lg border border-border px-4 py-2.5 text-sm text-muted transition hover:border-wine hover:text-wine disabled:cursor-not-allowed disabled:opacity-50"
        >
          {regenerating ? "Regenerating..." : "Revoke & generate new"}
        </button>
      </div>

      {(error || actionError) && (
        <p className="mt-3 text-sm text-wine">{actionError ?? error}</p>
      )}
    </div>
  );
}

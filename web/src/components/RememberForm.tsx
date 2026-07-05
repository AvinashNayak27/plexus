"use client";

import { FormEvent, useState } from "react";
import { apiFetch } from "@/lib/api";

type RememberFormProps = {
  onSuccess?: () => void;
};

export function RememberForm({ onSuccess }: RememberFormProps) {
  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setMessage(null);

    try {
      await apiFetch("/memory/remember", {
        method: "POST",
        body: JSON.stringify({ content }),
      });
      setContent("");
      setMessage(
        "Memory saved. Your knowledge graph is updating in the background — recall may take a moment to reflect new content.",
      );
      onSuccess?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to store memory");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="text-lg font-medium text-foreground">Remember</h2>
      <p className="mt-1 text-sm text-muted">Store new information in your knowledge graph.</p>
      <textarea
        value={content}
        onChange={(event) => setContent(event.target.value)}
        rows={5}
        required
        placeholder="What should Plexus remember?"
        className="mt-4 w-full rounded-lg border border-border bg-input px-4 py-3 text-foreground outline-none transition focus:border-wine focus:ring-2 focus:ring-wine/30"
      />
      {message && (
        <p className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-foreground">
          {message}
        </p>
      )}
      {error && (
        <p className="mt-3 rounded-lg border border-wine/40 bg-wine/20 px-3 py-2 text-sm text-foreground">
          {error}
        </p>
      )}
      <button
        type="submit"
        disabled={loading || !content.trim()}
        className="mt-4 rounded-lg bg-wine px-4 py-2.5 text-sm font-medium text-on-accent transition hover:bg-wine/90 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loading ? "Saving..." : "Save to memory"}
      </button>
    </form>
  );
}

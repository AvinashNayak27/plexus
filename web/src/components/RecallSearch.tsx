"use client";

import { FormEvent, useState } from "react";
import { apiFetch } from "@/lib/api";

export function RecallSearch() {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<unknown[]>([]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const data = await apiFetch<unknown[]>("/memory/recall", {
        method: "POST",
        body: JSON.stringify({ query, top_k: 10 }),
      });
      setResults(Array.isArray(data) ? data : [data]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Recall failed");
      setResults([]);
    } finally {
      setLoading(false);
    }
  }

  function renderResult(result: unknown) {
    if (typeof result === "string") {
      return <p className="text-foreground">{result}</p>;
    }

    if (result && typeof result === "object") {
      const record = result as Record<string, unknown>;
      const text =
        record.text ??
        record.content ??
        record.answer ??
        record.response ??
        JSON.stringify(result, null, 2);
      return (
        <pre className="whitespace-pre-wrap break-words font-sans text-sm text-foreground">
          {String(text)}
        </pre>
      );
    }

    return <p className="text-foreground">{String(result)}</p>;
  }

  return (
    <div className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="text-lg font-medium text-foreground">Recall</h2>
      <p className="mt-1 text-sm text-muted">Search your personal memory graph.</p>

      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          required
          placeholder="What do you want to recall?"
          className="flex-1 rounded-lg border border-border bg-input px-4 py-3 text-foreground outline-none transition focus:border-wine focus:ring-2 focus:ring-wine/30"
        />
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="rounded-lg bg-wine px-4 py-3 text-sm font-medium text-on-accent transition hover:bg-wine/90 disabled:cursor-not-allowed disabled:opacity-60 sm:min-w-28"
        >
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {error && (
        <p className="mt-3 rounded-lg border border-wine/40 bg-wine/20 px-3 py-2 text-sm text-foreground">
          {error}
        </p>
      )}

      <div className="mt-5 space-y-3">
        {results.length === 0 && !loading && !error && (
          <p className="text-sm text-muted">Results will appear here after you search.</p>
        )}
        {results.map((result, index) => (
          <article
            key={index}
            className="rounded-xl border border-border bg-surface-elevated p-4"
          >
            <p className="mb-2 text-xs uppercase tracking-wider text-muted">
              Result {index + 1}
            </p>
            {renderResult(result)}
          </article>
        ))}
      </div>
    </div>
  );
}

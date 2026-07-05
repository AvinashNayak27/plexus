"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  createApiKey,
  createMcpUrl,
  listApiKeys,
  revokeApiKey,
  type ApiKey,
  type CreatedApiKey,
  type McpUrlResponse,
} from "@/lib/api";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.trim() || "http://localhost:8000";

function formatDate(value: string | null) {
  if (!value) return "Never";
  return new Date(value).toLocaleString();
}

export function ApiKeyManager() {
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [newKeyName, setNewKeyName] = useState("API Key");
  const [createdKey, setCreatedKey] = useState<CreatedApiKey | null>(null);
  const [mcpUrl, setMcpUrl] = useState<McpUrlResponse | null>(null);
  const [creatingMcpUrl, setCreatingMcpUrl] = useState(false);
  const [copied, setCopied] = useState(false);
  const [copiedMcpUrl, setCopiedMcpUrl] = useState(false);

  const loadKeys = useCallback(async () => {
    try {
      const data = await listApiKeys();
      setKeys(data);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load API keys");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  async function handleCreate() {
    setCreating(true);
    setError(null);
    try {
      const key = await createApiKey(newKeyName.trim() || "API Key");
      setCreatedKey(key);
      setNewKeyName("API Key");
      await loadKeys();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create API key");
    } finally {
      setCreating(false);
    }
  }

  async function handleRevoke(keyId: string) {
    setError(null);
    try {
      await revokeApiKey(keyId);
      setKeys((current) => current.filter((key) => key.id !== keyId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to revoke API key");
    }
  }

  async function handleCopy() {
    if (!createdKey) return;
    await navigator.clipboard.writeText(createdKey.secret);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  async function handleCreateMcpUrl() {
    setCreatingMcpUrl(true);
    setError(null);
    try {
      const result = await createMcpUrl();
      setMcpUrl(result);
      await loadKeys();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create MCP URL");
    } finally {
      setCreatingMcpUrl(false);
    }
  }

  async function handleCopyMcpUrl() {
    if (!mcpUrl) return;
    await navigator.clipboard.writeText(mcpUrl.url);
    setCopiedMcpUrl(true);
    setTimeout(() => setCopiedMcpUrl(false), 2000);
  }

  return (
    <div className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="text-lg font-medium text-foreground">API access</h2>
      <p className="mt-1 text-sm text-muted">
        Generate keys to remember and recall from your dataset via the API without signing in.
      </p>

      <div className="mt-4 rounded-xl border border-border bg-surface-elevated p-4">
        <p className="text-xs uppercase tracking-[0.15em] text-muted">Usage</p>
        <p className="mt-2 font-mono text-xs text-foreground">
          Authorization: Bearer plx_...
        </p>
        <p className="mt-2 text-sm text-muted">
          Use the same endpoints as the app:{" "}
          <span className="font-mono text-xs text-foreground">POST /memory/remember</span>,{" "}
          <span className="font-mono text-xs text-foreground">POST /memory/recall</span>, and{" "}
          <span className="font-mono text-xs text-foreground">GET /memory/status</span>.
        </p>
        <p className="mt-1 font-mono text-xs text-muted">{API_URL}</p>
      </div>

      <div className="mt-4 rounded-xl border border-border bg-surface-elevated p-4">
        <p className="text-xs uppercase tracking-[0.15em] text-muted">MCP</p>
        <p className="mt-2 text-sm text-muted">
          Connect Cursor, Claude Desktop, or other MCP clients to your Plexus memory.
        </p>
        <button
          type="button"
          onClick={handleCreateMcpUrl}
          disabled={creatingMcpUrl}
          className="mt-3 rounded-lg bg-wine px-4 py-2.5 text-sm text-on-accent transition hover:opacity-90 disabled:opacity-50"
        >
          {creatingMcpUrl ? "Creating..." : "Get MCP URL"}
        </button>
      </div>

      {mcpUrl && (
        <div className="mt-4 rounded-xl border border-sand/40 bg-sand/10 p-4">
          <p className="text-sm font-medium text-foreground">MCP connection URL</p>
          <p className="mt-1 text-sm text-muted">
            A new API key was created for this MCP connection. Copy the URL now.
          </p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
            <code className="flex-1 break-all rounded-lg border border-border bg-input px-3 py-2 font-mono text-xs text-foreground">
              {mcpUrl.url}
            </code>
            <button
              type="button"
              onClick={handleCopyMcpUrl}
              className="rounded-lg border border-border px-4 py-2 text-sm text-foreground transition hover:border-sand"
            >
              {copiedMcpUrl ? "Copied" : "Copy URL"}
            </button>
          </div>
          <button
            type="button"
            onClick={() => setMcpUrl(null)}
            className="mt-3 text-sm text-muted transition hover:text-foreground"
          >
            Dismiss
          </button>
        </div>
      )}

      {createdKey && (
        <div className="mt-4 rounded-xl border border-sand/40 bg-sand/10 p-4">
          <p className="text-sm font-medium text-foreground">New API key created</p>
          <p className="mt-1 text-sm text-muted">
            Copy this key now. You won&apos;t be able to see it again.
          </p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
            <code className="flex-1 break-all rounded-lg border border-border bg-input px-3 py-2 font-mono text-xs text-foreground">
              {createdKey.secret}
            </code>
            <button
              type="button"
              onClick={handleCopy}
              className="rounded-lg border border-border px-4 py-2 text-sm text-foreground transition hover:border-sand"
            >
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <button
            type="button"
            onClick={() => setCreatedKey(null)}
            className="mt-3 text-sm text-muted transition hover:text-foreground"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="flex-1">
          <span className="text-sm text-muted">Key name</span>
          <input
            type="text"
            value={newKeyName}
            onChange={(event) => setNewKeyName(event.target.value)}
            className="mt-1 w-full rounded-lg border border-border bg-input px-3 py-2 text-sm text-foreground outline-none transition focus:border-sand"
            placeholder="API Key"
          />
        </label>
        <button
          type="button"
          onClick={handleCreate}
          disabled={creating}
          className="rounded-lg bg-wine px-4 py-2.5 text-sm text-on-accent transition hover:opacity-90 disabled:opacity-50"
        >
          {creating ? "Generating..." : "Generate API key"}
        </button>
      </div>

      {error && <p className="mt-3 text-sm text-wine">{error}</p>}

      <div className="mt-5">
        <h3 className="text-sm font-medium text-foreground">Active keys</h3>
        {loading ? (
          <p className="mt-2 text-sm text-muted">Loading...</p>
        ) : keys.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No API keys yet.</p>
        ) : (
          <ul className="mt-3 space-y-3">
            {keys.map((key) => (
              <li
                key={key.id}
                className="flex flex-col gap-3 rounded-xl border border-border bg-surface-elevated p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="text-sm font-medium text-foreground">{key.name}</p>
                  <p className="mt-1 font-mono text-xs text-muted">{key.key_prefix}</p>
                  <p className="mt-1 text-xs text-muted">
                    Created {formatDate(key.created_at)}
                    {key.last_used_at ? ` · Last used ${formatDate(key.last_used_at)}` : ""}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleRevoke(key.id)}
                  className="rounded-lg border border-border px-3 py-2 text-sm text-muted transition hover:border-wine hover:text-wine"
                >
                  Revoke
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

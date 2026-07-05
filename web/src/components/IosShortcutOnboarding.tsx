"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { ApiError, createApiKey, createMcpUrl } from "@/lib/api";
import {
  buildShortcutShareUrl,
  IOS_SHORTCUT_URL,
  markOnboardingComplete,
  markOnboardingSkippedForSession,
} from "@/lib/onboarding";

const POKE_RECIPE_URL = "https://poke.com/r/Y_kr7B5F7gD";

type StepStatus = "pending" | "active" | "completed";
type AgentChoice = "own" | "poke" | null;

function isShareAbort(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function StepIndicator({
  status,
  stepNumber,
  showConnector,
}: {
  status: StepStatus;
  stepNumber: number;
  showConnector: boolean;
}) {
  const isCompleted = status === "completed";
  const isActive = status === "active";

  return (
    <div className="flex flex-col items-center self-stretch">
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-medium transition-colors ${
          isCompleted
            ? "bg-sand text-on-accent"
            : isActive
              ? "bg-wine text-on-accent ring-4 ring-wine/20"
              : "border border-border bg-surface text-muted"
        }`}
      >
        {isCompleted ? (
          <svg viewBox="0 0 16 16" fill="none" className="h-4 w-4" aria-hidden="true">
            <path
              d="M3 8.5L6.5 12L13 4"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        ) : (
          stepNumber
        )}
      </div>
      {showConnector && (
        <div
          className={`mt-2 w-0.5 flex-1 min-h-6 ${
            isCompleted ? "bg-sand" : "bg-border"
          }`}
        />
      )}
    </div>
  );
}

function ActionGroup({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`flex w-full flex-col gap-2 sm:flex-row sm:flex-wrap ${className}`}>
      {children}
    </div>
  );
}

function ActionButton({
  variant = "secondary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
}) {
  const base =
    "inline-flex w-full items-center justify-center rounded-lg px-4 py-2.5 text-sm transition sm:w-auto";
  const styles = {
    primary: "bg-wine text-on-accent hover:opacity-90 disabled:opacity-50",
    secondary: "border border-border text-foreground hover:border-sand disabled:opacity-50",
    ghost: "text-muted hover:text-foreground",
  };

  return (
    <button
      type="button"
      className={`${base} ${styles[variant]} ${className}`}
      {...props}
    />
  );
}

function ActionLink({
  href,
  children,
  variant = "secondary",
  className = "",
  ...props
}: React.AnchorHTMLAttributes<HTMLAnchorElement> & {
  href: string;
  variant?: "primary" | "secondary";
}) {
  const base =
    "inline-flex w-full items-center justify-center rounded-lg px-4 py-2.5 text-sm transition sm:w-auto";
  const styles = {
    primary: "bg-wine text-on-accent hover:opacity-90",
    secondary: "border border-border text-foreground hover:border-sand",
  };

  return (
    <a href={href} className={`${base} ${styles[variant]} ${className}`} {...props}>
      {children}
    </a>
  );
}

function StepRow({
  status,
  stepNumber,
  title,
  description,
  children,
}: {
  status: StepStatus;
  stepNumber: number;
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  const isPending = status === "pending";

  return (
    <div className="flex gap-4">
      <StepIndicator status={status} stepNumber={stepNumber} showConnector={stepNumber < 3} />
      <div className={`flex-1 ${stepNumber < 3 ? "pb-6" : ""}`}>
        <p
          className={`text-sm font-semibold ${
            isPending ? "text-muted" : "text-foreground"
          }`}
        >
          {title}
        </p>
        <p className={`mt-0.5 text-sm ${isPending ? "text-muted/70" : "text-muted"}`}>
          {description}
        </p>
        {!isPending && children && <div className="mt-4">{children}</div>}
      </div>
    </div>
  );
}

export function IosShortcutOnboarding() {
  const router = useRouter();
  const [step1Done, setStep1Done] = useState(false);
  const [step2Done, setStep2Done] = useState(false);
  const [creating, setCreating] = useState(false);
  const [creatingMcp, setCreatingMcp] = useState(false);
  const [creatingPokeKey, setCreatingPokeKey] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fallbackUrl, setFallbackUrl] = useState<string | null>(null);
  const [mcpUrl, setMcpUrl] = useState<string | null>(null);
  const [pokeApiKey, setPokeApiKey] = useState<string | null>(null);
  const [agentChoice, setAgentChoice] = useState<AgentChoice>(null);
  const [copied, setCopied] = useState(false);
  const [copiedMcp, setCopiedMcp] = useState(false);
  const [copiedPokeKey, setCopiedPokeKey] = useState(false);

  function continueToDashboard() {
    markOnboardingComplete();
    router.push("/dashboard");
  }

  function skipForNow() {
    markOnboardingSkippedForSession();
    router.push("/dashboard");
  }

  async function copyText(url: string, setCopiedState: (value: boolean) => void) {
    try {
      await navigator.clipboard.writeText(url);
      setCopiedState(true);
      setTimeout(() => setCopiedState(false), 2000);
    } catch {
      setCopiedState(false);
    }
  }

  function stepStatus(step: 1 | 2 | 3): StepStatus {
    if (step === 1) {
      return step1Done ? "completed" : "active";
    }
    if (step === 2) {
      if (step2Done) return "completed";
      if (step1Done) return "active";
      return "pending";
    }
    if (step2Done) return "active";
    return "pending";
  }

  async function handleShareApiKey() {
    setCreating(true);
    setError(null);
    setFallbackUrl(null);
    setCopied(false);

    try {
      const key = await createApiKey("iOS Shortcut");
      const shareUrl = buildShortcutShareUrl(key.secret);

      if (navigator.share) {
        try {
          await navigator.share({
            title: "Plexus",
            text: "Add API key to Shortcuts",
            url: shareUrl,
          });
          setStep2Done(true);
          return;
        } catch (shareError) {
          // if (isShareAbort(shareError)) {
          //   setError("Sharing was cancelled. You can retry when you are ready.");
          //   return;
          // }
          // setError("Sharing failed. Copy the URL below and paste it into Shortcuts.");
        }
      }

      setFallbackUrl(shareUrl);
      await copyText(shareUrl, setCopied);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create an API key");
    } finally {
      setCreating(false);
    }
  }

  function markStep2Complete() {
    setStep2Done(true);
    setFallbackUrl(null);
  }

  async function handleOwnAgent() {
    setAgentChoice("own");
    setError(null);
    setCreatingMcp(true);

    try {
      const result = await createMcpUrl();
      setMcpUrl(result.url);
    } catch (err) {
      setAgentChoice(null);
      setError(err instanceof ApiError ? err.message : "Failed to create MCP URL");
    } finally {
      setCreatingMcp(false);
    }
  }

  async function handlePokeAgent() {
    setAgentChoice("poke");
    setError(null);
    setCreatingPokeKey(true);

    try {
      const key = await createApiKey("Poke");
      setPokeApiKey(key.secret);
      await copyText(key.secret, setCopiedPokeKey);
    } catch (err) {
      setAgentChoice(null);
      setError(err instanceof ApiError ? err.message : "Failed to create an API key");
    } finally {
      setCreatingPokeKey(false);
    }
  }

  async function handleShareMcpUrl() {
    if (!mcpUrl) {
      return;
    }

    setError(null);
    setCopiedMcp(false);

    if (navigator.share) {
      try {
        await navigator.share({
          title: "Plexus",
          text: "Add MCP URL to your AI client",
          url: mcpUrl,
        });
        continueToDashboard();
        return;
      } catch (shareError) {
        if (isShareAbort(shareError)) {
          setError("Sharing was cancelled. You can retry or copy the URL below.");
          return;
        }
        setError("Sharing failed. Copy the MCP URL below.");
      }
    }

    await copyText(mcpUrl, setCopiedMcp);
  }

  return (
    <div className="relative w-full max-w-2xl">
      <div className="absolute -top-14 right-0">
        <ThemeToggle />
      </div>

      <div className="rounded-2xl border border-border bg-card p-5 shadow-xl sm:p-8">
        <div className="text-center">
          <div className="flex justify-center">
            <Logo size={48} />
          </div>
          <h1 className="mt-4 text-3xl font-semibold text-foreground">Set up Plexus</h1>
          <p className="mt-2 text-sm text-muted">
            Your iOS Shortcut is how content gets into Plexus. Install it, connect your AI client,
            and start saving memories to your graph.
          </p>
          <p className="mt-3 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-sm text-muted">
            Share tweets, Substack posts, and PDFs from your iPhone — the Shortcut handles
            ingestion into your knowledge graph.
          </p>
        </div>

        <div className="mt-10">
          <StepRow
            status={stepStatus(1)}
            stepNumber={1}
            title="Get the Shortcut"
            description="Open the iCloud link on your iPhone"
          >
            <ActionGroup>
              <ActionLink
                href={IOS_SHORTCUT_URL}
                target="_blank"
                rel="noreferrer"
                onClick={() => setStep1Done(true)}
              >
                Open iCloud Shortcut
              </ActionLink>
              {!step1Done && (
                <ActionButton variant="ghost" onClick={() => setStep1Done(true)}>
                  Already installed
                </ActionButton>
              )}
            </ActionGroup>
          </StepRow>

          <StepRow
            status={stepStatus(2)}
            stepNumber={2}
            title="Add your API key"
            description="Share a fresh key to Shortcuts"
          >
            {!step2Done && (
              <ActionGroup>
                <ActionButton
                  variant="primary"
                  onClick={handleShareApiKey}
                  disabled={creating}
                >
                  {creating ? "Preparing..." : "Share API key to Shortcuts"}
                </ActionButton>
                <ActionButton variant="ghost" onClick={markStep2Complete}>
                  Already added
                </ActionButton>
              </ActionGroup>
            )}

            {/* {fallbackUrl && !step2Done && (
              <div className="mt-4 rounded-xl border border-sand/40 bg-sand/10 p-4">
                <p className="text-sm font-medium text-foreground">
                  Paste this URL into Shortcuts
                </p>
                <p className="mt-1 text-sm text-muted">
                  Sharing is not available in this browser. The URL was copied if clipboard access
                  is allowed.
                </p>
                <code className="mt-3 block break-all rounded-lg border border-border bg-input px-3 py-2 font-mono text-xs text-foreground">
                  {fallbackUrl}
                </code>
                <ActionGroup className="mt-3">
                  <ActionButton
                    variant="secondary"
                    onClick={() => copyText(fallbackUrl, setCopied)}
                  >
                    {copied ? "Copied" : "Copy URL"}
                  </ActionButton>
                  <ActionButton variant="primary" onClick={markStep2Complete}>
                    Done — continue
                  </ActionButton>
                </ActionGroup>
              </div>
            )} */}
          </StepRow>

          <StepRow
            status={stepStatus(3)}
            stepNumber={3}
            title="Connect your AI"
            description="Use your own MCP client or Plexus via Poke"
          >
            {!agentChoice && (
              <div className="space-y-3">
                <p className="text-sm text-muted">Do you have your own AI agent with MCP support?</p>
                <ActionGroup>
                  <ActionButton
                    variant="primary"
                    onClick={handleOwnAgent}
                    disabled={creatingMcp}
                  >
                    {creatingMcp ? "Creating MCP URL..." : "Yes — generate MCP URL"}
                  </ActionButton>
                  <ActionButton
                    variant="secondary"
                    onClick={handlePokeAgent}
                    disabled={creatingPokeKey}
                  >
                    {creatingPokeKey ? "Creating API key..." : "No — use Plexus via Poke"}
                  </ActionButton>
                </ActionGroup>
              </div>
            )}

            {agentChoice === "own" && mcpUrl && (
              <div className="space-y-4">
                <p className="text-sm text-muted">
                  A dedicated MCP key was created. Add this URL to Cursor, Claude Desktop, or
                  another MCP client.
                </p>
                <code className="block break-all rounded-lg border border-border bg-input px-3 py-2 font-mono text-xs text-foreground">
                  {mcpUrl}
                </code>
                <ActionGroup>
                  <ActionButton variant="primary" onClick={handleShareMcpUrl}>
                    {"share" in navigator ? "Share MCP URL" : copiedMcp ? "Copied" : "Copy MCP URL"}
                  </ActionButton>
                  <ActionButton variant="secondary" onClick={continueToDashboard}>
                    Continue to dashboard
                  </ActionButton>
                </ActionGroup>
              </div>
            )}

            {agentChoice === "poke" && pokeApiKey && (
              <div className="space-y-4">
                <p className="text-sm text-muted">
                  Poke needs a Plexus API key. Copy the key below, then open the Plexus recipe in
                  Poke and paste it when prompted.
                </p>
                <div>
                  <p className="text-xs uppercase tracking-[0.15em] text-muted">Your API key</p>
                  <code className="mt-2 block break-all rounded-lg border border-border bg-input px-3 py-2 font-mono text-xs text-foreground">
                    {pokeApiKey}
                  </code>
                  <ActionButton
                    variant="secondary"
                    className="mt-2"
                    onClick={() => copyText(pokeApiKey, setCopiedPokeKey)}
                  >
                    {copiedPokeKey ? "Copied" : "Copy API key"}
                  </ActionButton>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.15em] text-muted">Open in Poke</p>
                  <ActionLink
                    href={POKE_RECIPE_URL}
                    target="_blank"
                    rel="noreferrer"
                    variant="primary"
                    className="mt-2"
                  >
                    Open Plexus recipe in Poke
                  </ActionLink>
                </div>
                <ActionButton variant="secondary" onClick={continueToDashboard}>
                  Continue to dashboard
                </ActionButton>
              </div>
            )}
          </StepRow>
        </div>

        {error && (
          <p className="mt-4 rounded-lg border border-wine/40 bg-wine/20 px-3 py-2 text-sm text-foreground">
            {error}
          </p>
        )}

        <button
          type="button"
          onClick={skipForNow}
          className="mt-6 w-full text-sm text-muted transition hover:text-foreground"
        >
          Skip for now
        </button>
      </div>
    </div>
  );
}

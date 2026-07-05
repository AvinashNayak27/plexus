import { IOS_SHORTCUT_URL } from "@/lib/onboarding";

const CONTENT_TYPES = [
  { label: "Tweets", description: "Share from X or your browser" },
  { label: "Substack blogs", description: "Send posts straight from Safari" },
  { label: "PDFs", description: "Share documents from Files or any app" },
];

export function ShortcutIngestionGuide() {
  return (
    <section className="rounded-2xl border border-border bg-surface p-5 sm:p-6">
      <p className="text-xs uppercase tracking-[0.15em] text-muted">Get started</p>
      <h2 className="mt-2 text-lg font-medium text-foreground">
        Share content to Plexus via your iOS Shortcut
      </h2>
      <p className="mt-1 text-sm text-muted">
        Your Shortcut is the way to add things to your memory graph. Use the share sheet on your
        iPhone to send:
      </p>

      <ul className="mt-4 space-y-3">
        {CONTENT_TYPES.map((item) => (
          <li
            key={item.label}
            className="flex items-start gap-3 rounded-xl border border-border bg-surface-elevated px-4 py-3"
          >
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-sand/20 text-sand">
              <svg viewBox="0 0 16 16" fill="none" className="h-3 w-3" aria-hidden="true">
                <path
                  d="M3 8.5L6.5 12L13 4"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            <span>
              <span className="text-sm font-medium text-foreground">{item.label}</span>
              <span className="mt-0.5 block text-sm text-muted">{item.description}</span>
            </span>
          </li>
        ))}
      </ul>

      <a
        href={IOS_SHORTCUT_URL}
        target="_blank"
        rel="noreferrer"
        className="mt-4 inline-flex w-full items-center justify-center rounded-lg border border-border px-4 py-2.5 text-sm text-foreground transition hover:border-sand sm:w-auto"
      >
        Open iOS Shortcut
      </a>
    </section>
  );
}

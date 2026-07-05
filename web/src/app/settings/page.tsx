"use client";

import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { ApiKeyManager } from "@/components/ApiKeyManager";
import { DatasetStatus } from "@/components/DatasetStatus";
import { LogOutIcon } from "@/components/NavIcons";
import { ThemeToggle } from "@/components/ThemeToggle";
import { createClient } from "@/lib/supabase/client";

export default function SettingsPage() {
  const router = useRouter();

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    localStorage.clear();
    router.push("/login");
    router.refresh();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Settings</h1>
          <p className="mt-1 text-sm text-muted">Manage your workspace and preferences.</p>
        </div>

        <DatasetStatus />

        <ApiKeyManager />

        <div className="rounded-2xl border border-border bg-surface p-5">
          <h2 className="text-lg font-medium text-foreground">Appearance</h2>
          <p className="mt-1 text-sm text-muted">Switch between light and dark mode.</p>
          <div className="mt-4">
            <ThemeToggle />
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-5">
          <h2 className="text-lg font-medium text-foreground">Account</h2>
          <p className="mt-1 text-sm text-muted">Sign out of your Plexus workspace.</p>
          <button
            type="button"
            onClick={handleSignOut}
            className="mt-4 inline-flex items-center gap-2 rounded-lg border border-border px-4 py-2.5 text-sm text-muted transition hover:border-sand hover:text-foreground"
          >
            <LogOutIcon />
            Log out
          </button>
        </div>
      </div>
    </AppShell>
  );
}

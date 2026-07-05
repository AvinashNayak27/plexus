"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/Logo";
import {
  DashboardIcon,
  RecallIcon,
  RememberIcon,
  SettingsIcon,
} from "@/components/NavIcons";

const mainTabs = [
  { href: "/dashboard", label: "Dashboard", Icon: DashboardIcon },
  { href: "/remember", label: "Remember", Icon: RememberIcon },
  { href: "/recall", label: "Recall", Icon: RecallIcon },
] as const;

type AppShellProps = {
  children: React.ReactNode;
  wide?: boolean;
};

function navLinkClass(isActive: boolean) {
  return `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive
      ? "bg-surface text-foreground"
      : "text-muted hover:bg-surface/60 hover:text-foreground"
  }`;
}

export function AppShell({ children, wide = false }: AppShellProps) {
  const pathname = usePathname();
  const isSettingsActive = pathname === "/settings";

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-header">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3 sm:px-6 lg:px-8">
          <Logo size={28} href="/dashboard" />

          <nav className="flex items-center gap-1">
            {mainTabs.map((tab) => {
              const isActive = pathname === tab.href;
              const Icon = tab.Icon;
              return (
                <Link
                  key={tab.href}
                  href={tab.href}
                  className={navLinkClass(isActive)}
                  aria-current={isActive ? "page" : undefined}
                >
                  <Icon />
                  <span className="hidden sm:inline">{tab.label}</span>
                </Link>
              );
            })}
          </nav>

          <Link
            href="/settings"
            className={`${navLinkClass(isSettingsActive)} ml-auto`}
            aria-current={isSettingsActive ? "page" : undefined}
          >
            <SettingsIcon />
            <span className="hidden sm:inline">Settings</span>
          </Link>
        </div>
      </header>

      <main
        className={`mx-auto px-4 py-8 sm:px-6 lg:px-8 ${wide ? "max-w-7xl" : "max-w-3xl"}`}
      >
        {children}
      </main>
    </div>
  );
}

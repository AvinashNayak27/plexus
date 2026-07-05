"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { IosShortcutOnboarding } from "@/components/IosShortcutOnboarding";
import { isOnboardingComplete } from "@/lib/onboarding";

export default function OnboardingPage() {
  const router = useRouter();

  useEffect(() => {
    if (isOnboardingComplete()) {
      router.replace("/dashboard");
    }
  }, [router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-20">
      <IosShortcutOnboarding />
    </main>
  );
}

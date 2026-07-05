"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { MindMap } from "@/components/MindMap";
import { ProcessingJobs } from "@/components/ProcessingJobs";
import { ShortcutIngestionGuide } from "@/components/ShortcutIngestionGuide";
import {
  hasSkippedOnboardingForSession,
  isOnboardingComplete,
} from "@/lib/onboarding";

export default function DashboardPage() {
  const router = useRouter();
  const [graphRefreshKey, setGraphRefreshKey] = useState(0);
  const [showIngestionGuide, setShowIngestionGuide] = useState(false);

  useEffect(() => {
    if (!isOnboardingComplete() && !hasSkippedOnboardingForSession()) {
      router.replace("/onboarding");
      return;
    }

    setShowIngestionGuide(isOnboardingComplete());
  }, [router]);

  const handleJobsSettled = useCallback(() => {
    setGraphRefreshKey((key) => key + 1);
  }, []);

  return (
    <AppShell wide>
      <div className="space-y-6">
        {/* {showIngestionGuide && <ShortcutIngestionGuide />} */}
        <ProcessingJobs onJobsSettled={handleJobsSettled} />
        <MindMap refreshKey={graphRefreshKey} />
      </div>
    </AppShell>
  );
}

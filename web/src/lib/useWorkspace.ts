"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch, type MemoryStatus, type UserProfile } from "@/lib/api";

export function useWorkspace() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [status, setStatus] = useState<MemoryStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const [profileData, statusData] = await Promise.all([
      apiFetch<UserProfile>("/users/me"),
      apiFetch<MemoryStatus>("/memory/status"),
    ]);
    setProfile(profileData);
    setStatus(statusData);
    setError(null);
    return { profile: profileData, status: statusData };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const result = await refresh();
        if (!cancelled) {
          setProfile(result.profile);
          setStatus(result.status);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load workspace");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [refresh]);

  return { profile, status, error, loading, refresh };
}

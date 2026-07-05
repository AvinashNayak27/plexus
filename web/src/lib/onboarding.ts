const PRODUCTION_APP_URL = "https://plexus-zeta.vercel.app";

export const ONBOARDING_COMPLETE_KEY = "plexus_onboarding_complete";
const ONBOARDING_SKIPPED_SESSION_KEY = "plexus_onboarding_skipped_session";
export const IOS_SHORTCUT_URL =
  "https://www.icloud.com/shortcuts/bfabe8de82a0412390c2b20fee60ee10";

function getAppUrl() {
  const configuredUrl = process.env.NEXT_PUBLIC_APP_URL;
  if (configuredUrl) {
    return configuredUrl;
  }

  if (typeof window !== "undefined" && window.location.origin.includes("localhost")) {
    return window.location.origin;
  }

  return PRODUCTION_APP_URL;
}

export function buildShortcutShareUrl(apiKey: string) {
  const url = new URL(getAppUrl());
  url.searchParams.set("synapsis_key", apiKey);
  return url.toString();
}

export function isOnboardingComplete() {
  if (typeof window === "undefined") {
    return false;
  }

  return localStorage.getItem(ONBOARDING_COMPLETE_KEY) === "1";
}

export function markOnboardingComplete() {
  localStorage.setItem(ONBOARDING_COMPLETE_KEY, "1");
  sessionStorage.removeItem(ONBOARDING_SKIPPED_SESSION_KEY);
}

export function hasSkippedOnboardingForSession() {
  if (typeof window === "undefined") {
    return false;
  }

  return sessionStorage.getItem(ONBOARDING_SKIPPED_SESSION_KEY) === "1";
}

export function markOnboardingSkippedForSession() {
  sessionStorage.setItem(ONBOARDING_SKIPPED_SESSION_KEY, "1");
}

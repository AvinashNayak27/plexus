import { createClient } from "@/lib/supabase/client";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.trim() || "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function getAccessToken(): Promise<string | null> {
  const supabase = createClient();
  const {
    data: { user },
    error,
  } = await supabase.auth.getUser();
  if (error || !user) {
    return null;
  }

  const {
    data: { session },
  } = await supabase.auth.getSession();
  return session?.access_token ?? null;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = await getAccessToken();
  if (!token) {
    throw new ApiError("Not authenticated", 401);
  }

  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail ?? body.message ?? detail;
    } catch {
      // ignore parse errors
    }
    throw new ApiError(String(detail), response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export type UserProfile = {
  id: string;
  email: string | null;
  display_name: string | null;
  cognee_dataset_id: string | null;
  cognee_dataset_name: string;
};

export type MemoryStatus = {
  configured: boolean;
  connected: boolean;
  url: string | null;
  dataset_id: string | null;
  dataset_name: string;
};

export type GraphNode = {
  id: string;
  label: string;
  type: string;
  properties?: Record<string, unknown>;
};

export type GraphEdge = {
  source: string;
  target: string;
  label: string;
};

export type GraphResponse = {
  nodes: GraphNode[];
  edges: GraphEdge[];
};

export type MemoryDataItem = {
  id: string;
  name: string;
  created_at: string | null;
  updated_at: string | null;
  extension: string | null;
  mime_type: string | null;
};

export type ApiKey = {
  id: string;
  name: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
};

export type CreatedApiKey = ApiKey & {
  secret: string;
};

export type McpUrlResponse = {
  url: string;
  key_id: string;
  secret: string;
};

export type RememberJob = {
  id: string;
  url: string;
  app_name: string;
  status: "pending" | "processing" | "completed" | "failed";
  error: string | null;
  attempts: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
};

export function listApiKeys() {
  return apiFetch<ApiKey[]>("/api-keys");
}

export function createApiKey(name: string) {
  return apiFetch<CreatedApiKey>("/api-keys", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export function createMcpUrl() {
  return apiFetch<McpUrlResponse>("/api-keys/mcp-url", { method: "POST" });
}

export function revokeApiKey(keyId: string) {
  return apiFetch<void>(`/api-keys/${keyId}`, { method: "DELETE" });
}

export function listMemoryData() {
  return apiFetch<MemoryDataItem[]>("/memory/data");
}

export function forgetMemory(dataId: string) {
  return apiFetch<Record<string, unknown>>("/memory/forget", {
    method: "POST",
    body: JSON.stringify({ data_id: dataId }),
  });
}

export type RegenerateDatasetResponse = {
  profile: UserProfile;
  configured: boolean;
  connected: boolean;
  url: string | null;
  dataset_id: string | null;
  dataset_name: string;
};

export function regenerateDataset() {
  return apiFetch<RegenerateDatasetResponse>("/memory/dataset/regenerate", {
    method: "POST",
  });
}

export function listRememberJobs() {
  return apiFetch<RememberJob[]>("/memory/remember-jobs");
}

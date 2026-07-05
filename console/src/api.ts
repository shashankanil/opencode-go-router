const KEY_STORAGE = "router_api_key";

export function getApiKey(): string {
  return localStorage.getItem(KEY_STORAGE) || "local-router-key";
}

export function setApiKey(key: string) {
  localStorage.setItem(KEY_STORAGE, key);
}

async function adminFetch(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${getApiKey()}`);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

export type RouterConfig = Record<string, unknown>;

export async function fetchMeta() {
  return adminFetch("/api/admin/meta");
}

export async function fetchConfig(): Promise<{ config: RouterConfig }> {
  return adminFetch("/api/admin/config");
}

export async function applyConfig(config: RouterConfig) {
  return adminFetch("/api/admin/config", {
    method: "PUT",
    body: JSON.stringify({ config }),
  });
}

export async function classify(text: string, quotaMode?: string) {
  return adminFetch("/api/admin/classify", {
    method: "POST",
    body: JSON.stringify({ text, quota_mode: quotaMode }),
  });
}

export async function fetchLogs(limit = 40) {
  return adminFetch(`/api/admin/logs?limit=${limit}`);
}
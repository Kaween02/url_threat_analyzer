export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_KEY = "uta_token";
const TIMEOUT_MS = 20000;

/** Fired when an authenticated request returns 401, so the UI can log out. */
export const UNAUTHORIZED_EVENT = "uta:unauthorized";

export type User = { id: number; name: string; email: string };

export type Scan = {
  id: number;
  url: string;
  risk: string;
  score: number;
  explanation: string;
  indicators: string[];
  created_at: string;
};

export type ScanStats = {
  total: number;
  high_risk: number;
  suspicious: number;
  low_risk: number;
  safe: number;
};

export function token(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(value: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, value);
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
}

function messageFromDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item &&
        typeof (item as { msg?: unknown }).msg === "string"
          ? (item as { msg: string }).msg
          : null
      )
      .filter((message): message is string => Boolean(message));
    if (messages.length) return messages.join(" ");
  }
  return fallback;
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
  auth = true
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  const saved = auth ? token() : null;
  if (saved) headers.set("Authorization", `Bearer ${saved}`);

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  const external = options.signal;
  const abortFromOutside = () => controller.abort();
  if (external) {
    if (external.aborted) controller.abort();
    else external.addEventListener("abort", abortFromOutside);
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers,
      cache: "no-store",
      signal: controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("The server took too long to respond. Please try again.");
    }
    throw new Error("Cannot reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
    external?.removeEventListener("abort", abortFromOutside);
  }

  if (response.status === 401 && auth) {
    clearToken();
    if (typeof window !== "undefined") {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
  }

  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    try {
      const data = await response.json();
      message = messageFromDetail(data?.detail, message);
    } catch {
      // Keep the generic message if the body is not JSON.
    }
    throw new Error(message);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

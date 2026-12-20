import { SITE_CONFIG } from "@/lib/constants";
import type { ApiErrorEnvelope, HealthResponse } from "@/types/api";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: ApiErrorEnvelope["error"]["details"];

  constructor(
    message: string,
    status: number,
    code = "api_error",
    requestId: string | null = null,
    details: ApiErrorEnvelope["error"]["details"] = [],
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

const GUEST_CART_STORAGE_KEY = "mc_guest_cart_token";
const GUEST_CART_HEADER = "X-Guest-Cart-Token";
const GUEST_CART_CLEAR_HEADER = "X-Guest-Cart-Clear";

function readGuestCartToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(GUEST_CART_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeGuestCartToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(GUEST_CART_STORAGE_KEY, token);
  } catch {
    // ignore storage quota / privacy mode errors
  }
}

function clearGuestCartToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(GUEST_CART_STORAGE_KEY);
  } catch {
    // ignore
  }
}

let activeRefreshPromise: Promise<boolean> | null = null;

async function tryRefreshSession(): Promise<boolean> {
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }
  activeRefreshPromise = fetch(`${SITE_CONFIG.apiBaseUrl}/auth/refresh`, {
    method: "POST",
    headers: { Accept: "application/json" },
    credentials: "include",
    cache: "no-store",
  })
    .then((res) => res.ok)
    .catch(() => false)
    .finally(() => {
      activeRefreshPromise = null;
    });
  return activeRefreshPromise;
}

export interface ApiFetchOptions extends RequestInit {
  skipAuthRefresh?: boolean;
}

export async function apiFetch<T>(path: string, init?: ApiFetchOptions): Promise<T> {
  const { skipAuthRefresh = false, ...fetchInit } = init ?? {};
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${SITE_CONFIG.apiBaseUrl}${normalizedPath}`;

  const isFormData = typeof FormData !== "undefined" && fetchInit.body instanceof FormData;
  const doRequest = () => {
    const guestCartToken = readGuestCartToken();
    return fetch(url, {
      ...fetchInit,
      headers: {
        Accept: "application/json",
        ...(fetchInit.body && !isFormData ? { "Content-Type": "application/json" } : {}),
        ...(guestCartToken ? { [GUEST_CART_HEADER]: guestCartToken } : {}),
        ...fetchInit.headers,
      },
      credentials: "include",
      cache: "no-store",
    });
  };

  let response = await doRequest();

  if (response.headers.get(GUEST_CART_CLEAR_HEADER) === "1") {
    clearGuestCartToken();
  } else {
    const nextGuestToken = response.headers.get(GUEST_CART_HEADER);
    if (nextGuestToken) {
      writeGuestCartToken(nextGuestToken);
    }
  }

  if (
    response.status === 401 &&
    !skipAuthRefresh &&
    !normalizedPath.startsWith("/auth/login") &&
    !normalizedPath.startsWith("/auth/register") &&
    !normalizedPath.startsWith("/auth/refresh")
  ) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      response = await doRequest();
    }
  }

  if (!response.ok) {
    let payload: ApiErrorEnvelope | null = null;
    try {
      payload = (await response.json()) as ApiErrorEnvelope;
    } catch {
      payload = null;
    }
    throw new ApiClientError(
      payload?.error?.message ?? `Request failed with status ${response.status}.`,
      response.status,
      payload?.error?.code ?? "http_error",
      payload?.request_id ?? response.headers.get("x-request-id"),
      payload?.error?.details ?? [],
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function fetchBackendHealth(): Promise<{
  ok: boolean;
  data: HealthResponse | null;
  error: string | null;
}> {
  try {
    const response = await fetch(`${SITE_CONFIG.apiBaseUrl}/health`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });

    const data = (await response.json()) as HealthResponse;
    if (response.ok && data.status === "ok") {
      return { ok: true, data, error: null };
    }
    return {
      ok: false,
      data,
      error: data.database?.status === "down" ? "Database connection unavailable." : "Service degraded.",
    };
  } catch {
    return {
      ok: false,
      data: null,
      error: "Backend API is unreachable. Start FastAPI on port 8000 to verify live connectivity.",
    };
  }
}

"use client";

export class StaffError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
function csrf() {
  const raw = document.cookie
    .split("; ")
    .find((value) => value.startsWith("ssca_csrf="));
  return raw ? decodeURIComponent(raw.slice("ssca_csrf=".length)) : "";
}
async function raw(path: string, method = "GET", body?: unknown) {
  return fetch(`/api/staff/${path}`, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(method === "GET" ? {} : { "X-CSRF-Token": csrf() }),
    },
    body: method === "GET" ? undefined : JSON.stringify(body || {}),
    signal: AbortSignal.timeout(20000),
  });
}
let refreshing: Promise<boolean> | null = null;
async function refresh() {
  if (!refreshing) {
    const renew = async () => {
      const response = await raw("auth/refresh", "POST");
      if (response.status >= 500)
        throw new StaffError(
          "Session renewal is temporarily unavailable. Please retry.",
          response.status,
        );
      return response.ok;
    };
    // Serialize cookie rotation across tabs where the browser supports Web Locks.
    const coordinated = async () =>
      navigator.locks
        ? await navigator.locks.request("ssca-session-renewal", renew)
        : await renew();
    refreshing = coordinated().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}
export async function staffRequest<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  try {
    let response = await raw(path, method, body);
    if (
      response.status === 401 &&
      !["auth/login", "auth/refresh", "auth/logout"].includes(path) &&
      csrf() &&
      (await refresh())
    )
      response = await raw(path, method, body);
    const data = await response.json();
    if (!response.ok) {
      const message =
        response.status === 429
          ? `Too many attempts. Try again in about ${Math.max(1, Math.ceil(Number(response.headers.get("Retry-After") || 900) / 60))} minute(s).`
          : typeof data.detail === "string"
            ? data.detail
            : "Please check the values and retry.";
      throw new StaffError(message, response.status);
    }
    return data as T;
  } catch (error) {
    if (error instanceof StaffError) throw error;
    throw new StaffError(
      "We could not confirm the action. Check your connection and retry. Reload an enquiry before repeating an uncertain update.",
      503,
    );
  }
}

export type StaffUser = {
  id: number;
  username: string;
  roles: string[];
  can_manage_enquiries: boolean;
  can_manage_academy: boolean;
};
export type EnquirySummary = {
  reference: string;
  contact_name: string;
  preferred_branch: string;
  status: string;
  version: number;
  created_at: string;
  updated_at: string;
};
export type EnquiryDetail = EnquirySummary & {
  email: string;
  phone: string | null;
  message: string;
  consent_version: string;
  consent_at: string;
  history: {
    id: number;
    actor: string;
    actor_user_id: number | null;
    previous_status: string | null;
    status: string;
    note: string;
    created_at: string;
  }[];
};
export type Session = {
  id: string;
  current: boolean;
  created_at: string;
  expires_at: string;
};
export const statuses = [
  "new",
  "contacted",
  "trial_scheduled",
  "trial_completed",
  "closed",
];
export function label(value: string) {
  return value.replaceAll("_", " ");
}
export function date(value: string) {
  return new Date(value.endsWith("Z") ? value : `${value}Z`).toLocaleString(
    "en-IN",
    { timeZone: "Asia/Kolkata" },
  );
}

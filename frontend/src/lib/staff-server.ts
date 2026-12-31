import "server-only";
import { NextRequest, NextResponse } from "next/server";

const ACCESS = "ssca_access",
  REFRESH = "ssca_refresh",
  CSRF = "ssca_csrf";
const noStore = {
  "Cache-Control": "no-store, private",
  Pragma: "no-cache",
  Vary: "Cookie",
};
function failure(detail: string, status: number) {
  return NextResponse.json({ detail }, { status, headers: noStore });
}

function site(request: NextRequest) {
  const url = new URL(
    process.env.NEXT_PUBLIC_SITE_URL ||
      `${request.nextUrl.protocol}//${request.headers.get("host") || request.nextUrl.host}`,
  );
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.protocol !== "https:" && !local) throw new Error("HTTPS is required");
  return { origin: url.origin, secure: url.protocol === "https:" };
}

function clearCookies(response: NextResponse, secure: boolean) {
  for (const [name, path] of [
    [ACCESS, "/"],
    [REFRESH, "/api/staff/auth"],
    [CSRF, "/"],
  ]) {
    response.cookies.set(name, "", {
      path,
      maxAge: 0,
      httpOnly: name !== CSRF,
      sameSite: "strict",
      secure,
    });
  }
}

function setTokens(
  response: NextResponse,
  tokens: Record<string, unknown>,
  secure: boolean,
) {
  if (
    typeof tokens.access_token !== "string" ||
    typeof tokens.refresh_token !== "string" ||
    typeof tokens.csrf_token !== "string" ||
    typeof tokens.access_max_age !== "number" ||
    typeof tokens.refresh_max_age !== "number" ||
    tokens.access_max_age < 1 ||
    tokens.access_max_age > 1800 ||
    tokens.refresh_max_age < 1 ||
    tokens.refresh_max_age > 2592000
  )
    throw new Error("Invalid session response");
  const common = { secure, sameSite: "strict" as const };
  response.cookies.set(ACCESS, tokens.access_token, {
    ...common,
    httpOnly: true,
    path: "/",
    maxAge: tokens.access_max_age,
  });
  response.cookies.set(REFRESH, tokens.refresh_token, {
    ...common,
    httpOnly: true,
    path: "/api/staff/auth",
    maxAge: tokens.refresh_max_age,
  });
  response.cookies.set(CSRF, tokens.csrf_token, {
    ...common,
    httpOnly: false,
    path: "/",
    maxAge: tokens.refresh_max_age,
  });
}

async function boundedJson(request: NextRequest) {
  if (
    request.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !==
    "application/json"
  )
    return failure("Use a JSON request.", 415);
  const reader = request.body?.getReader();
  if (!reader) return {};
  let size = 0;
  const chunks: Uint8Array[] = [];
  while (true) {
    const result = await reader.read();
    if (result.done) break;
    size += result.value.byteLength;
    if (size > 8192) {
      await reader.cancel();
      return failure("Request is too large.", 413);
    }
    chunks.push(result.value);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return failure("Invalid request.", 400);
  }
}

export async function staffGateway(request: NextRequest, path: string) {
  const allowed: Record<string, string[]> = {
    "auth/login": ["POST"],
    "auth/refresh": ["POST"],
    "auth/logout": ["POST"],
    "auth/me": ["GET"],
    "auth/sessions": ["GET"],
    "auth/sessions/revoke": ["POST"],
    enquiries: ["GET"],
    "enquiries/search": ["POST"],
    "academy/overview": ["GET"],
    "academy/branches": ["POST"],
    "academy/seasons": ["POST"],
    "academy/batches": ["POST"],
    "academy/players": ["POST"],
    "academy/players/search": ["POST"],
  };
  const methods = Object.hasOwn(allowed, path)
    ? allowed[path]
    : /^academy\/(branches|seasons|batches)\/[1-9]\d*$/.test(path)
      ? ["PATCH"]
      : /^academy\/players\/[1-9]\d*$/.test(path)
        ? ["GET", "PATCH"]
        : /^academy\/players\/[1-9]\d*\/role$/.test(path)
          ? ["POST"]
          : /^academy\/players\/[1-9]\d*\/history$/.test(path)
            ? ["GET"]
    : /^enquiries\/[0-9a-f-]{36}$/i.test(path)
      ? ["GET", "PATCH"]
      : null;
  if (!methods) return failure("Not found.", 404);
  if (!methods.includes(request.method))
    return failure("Method not allowed.", 405);
  try {
    const context = site(request);
    const write = request.method !== "GET";
    if (write && request.headers.get("origin") !== context.origin)
      return failure("Submit this action from the staff portal.", 403);
    if (
      write &&
      path !== "auth/login" &&
      !request.cookies.get(ACCESS)?.value &&
      !request.cookies.get(REFRESH)?.value &&
      !request.cookies.get(CSRF)?.value
    )
      return failure("Please sign in again.", 401);
    const csrf = request.headers.get("x-csrf-token") || "";
    if (
      write &&
      path !== "auth/login" &&
      (!csrf || csrf !== request.cookies.get(CSRF)?.value)
    )
      return failure("Session security check failed. Reload and retry.", 403);
    const key = process.env.STAFF_GATEWAY_KEY;
    const backend = process.env.BACKEND_URL;
    if (!key || key.length < 32 || !backend)
      return failure("Staff service is temporarily unavailable.", 503);
    let body = write ? await boundedJson(request) : undefined;
    if (body instanceof NextResponse) return body;
    if (path === "auth/refresh" || path === "auth/logout") {
      const refresh = request.cookies.get(REFRESH)?.value;
      if (!refresh) {
        const response = failure("Please sign in again.", 401);
        clearCookies(response, context.secure);
        return response;
      }
      body = { refresh_token: refresh };
    }
    const auth = request.cookies.get(ACCESS)?.value;
    const upstream = await fetch(
      `${backend.replace(/\/$/, "")}/api/v1/staff/${path}${request.method === "GET" ? request.nextUrl.search : ""}`,
      {
        method: request.method,
        headers: {
          "Content-Type": "application/json",
          "X-Staff-Key": key,
          ...(auth ? { Authorization: `Bearer ${auth}` } : {}),
          ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        },
        body: write ? JSON.stringify(body) : undefined,
        cache: "no-store",
        signal: AbortSignal.timeout(15000),
        redirect: "error",
      },
    );
    if (
      ![200, 201, 400, 401, 403, 404, 405, 409, 422, 429, 503].includes(
        upstream.status,
      )
    )
      return failure(
        "Staff service is temporarily unavailable. Please retry.",
        503,
      );
    const data = await upstream.json();
    const tokenResponse =
      upstream.ok && (path === "auth/login" || path === "auth/refresh");
    const response = NextResponse.json(
      tokenResponse ? { user: data.user } : data,
      { status: upstream.status, headers: noStore },
    );
    if (tokenResponse) setTokens(response, data, context.secure);
    if (
      (path === "auth/logout" && (upstream.ok || upstream.status === 401)) ||
      (path === "auth/refresh" && upstream.status === 401) ||
      data.signed_out === true
    )
      clearCookies(response, context.secure);
    if (upstream.status === 429)
      response.headers.set(
        "Retry-After",
        upstream.headers.get("Retry-After") || "900",
      );
    return response;
  } catch {
    return failure(
      "Staff service is temporarily unavailable. Please retry.",
      503,
    );
  }
}

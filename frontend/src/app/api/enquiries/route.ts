import { timingSafeEqual } from "node:crypto";
import { NextRequest } from "next/server";

const headers = { "Cache-Control": "no-store" };
function failure(detail: string, status: number) {
  return Response.json({ detail }, { status, headers });
}

export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  // Next's internal request URL can use localhost even when the browser uses
  // 127.0.0.1. The Host header retains the browser-facing local authority.
  let allowedOrigin: string;
  try {
    allowedOrigin = process.env.NEXT_PUBLIC_SITE_URL
      ? new URL(process.env.NEXT_PUBLIC_SITE_URL).origin
      : `${request.nextUrl.protocol}//${request.headers.get("host") || request.nextUrl.host}`;
  } catch {
    return failure("Enquiries are temporarily unavailable.", 503);
  }
  if (!origin || !sameValue(origin, allowedOrigin))
    return failure("Please submit the form from the academy website.", 403);
  if (
    !request.headers
      .get("content-type")
      ?.toLowerCase()
      .startsWith("application/json")
  )
    return failure("Use a JSON enquiry form.", 415);
  const gatewayKey = process.env.ADMISSIONS_GATEWAY_KEY;
  const apiUrl = process.env.BACKEND_URL;
  if (!gatewayKey || gatewayKey.length < 32 || !apiUrl)
    return failure(
      "Enquiries are temporarily unavailable. Please try again later.",
      503,
    );
  try {
    const reader = request.body?.getReader();
    if (!reader) return failure("Please complete the enquiry form.", 400);
    const chunks: Uint8Array[] = [];
    let length = 0;
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      length += chunk.value.byteLength;
      if (length > 8192) {
        await reader.cancel();
        return failure("Your enquiry is too large.", 413);
      }
      chunks.push(chunk.value);
    }
    const body = Buffer.concat(chunks).toString("utf8");
    try {
      JSON.parse(body);
    } catch {
      return failure("Please check your enquiry and try again.", 400);
    }
    const upstream = await fetch(
      `${apiUrl.replace(/\/$/, "")}/api/v1/admissions/enquiries`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Admissions-Key": gatewayKey,
        },
        body,
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
        redirect: "error",
      },
    );
    if (![201, 409, 422, 429, 503].includes(upstream.status))
      return failure("Your enquiry could not be saved. Please try again.", 503);
    const responseHeaders: Record<string, string> = { ...headers };
    if (upstream.status === 429)
      responseHeaders["Retry-After"] =
        upstream.headers.get("Retry-After") || "900";
    return Response.json(await upstream.json(), {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return failure(
      "We could not confirm that your enquiry was saved. Please retry with the same form.",
      503,
    );
  }
}

function sameValue(left: string, right: string) {
  const a = Buffer.from(left),
    b = Buffer.from(right);
  return a.length === b.length && timingSafeEqual(a, b);
}

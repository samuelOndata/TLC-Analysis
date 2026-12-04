import { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type RouteContext = { params: Promise<{ path: string[] }> };

function allowed(path: string[]): boolean {
  if (path.length === 1 && path[0] === "health") return true;
  if (path.length === 1 && path[0] === "chat") return true;
  if (path.length === 2 && path[0] === "drafts" && /^[a-f0-9-]{36}$/.test(path[1])) return true;
  if (
    path.length === 3 &&
    path[0] === "drafts" &&
    /^[a-f0-9-]{36}$/.test(path[1]) &&
    ["superset", "publish"].includes(path[2])
  ) return true;
  return false;
}

async function proxy(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  if (!allowed(path)) return Response.json({ detail: "Not found" }, { status: 404 });
  const base = process.env.AI_API_URL;
  if (!base) return Response.json({ detail: "AI API is not configured" }, { status: 503 });
  const headers = new Headers({ "Content-Type": request.headers.get("content-type") || "application/json" });
  const body = ["GET", "HEAD"].includes(request.method) ? undefined : await request.text();
  try {
    const upstreamPath = path.length === 1 && path[0] === "health"
      ? "/health"
      : `/api/${path.map(encodeURIComponent).join("/")}`;
    const upstream = await fetch(`${base}${upstreamPath}`, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: { "Content-Type": upstream.headers.get("content-type") || "application/json" },
    });
  } catch {
    return Response.json({ detail: "AI API is unavailable" }, { status: 503 });
  }
}

export const GET = proxy;
export const POST = proxy;

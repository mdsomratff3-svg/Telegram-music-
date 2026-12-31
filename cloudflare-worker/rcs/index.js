const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, x-api-key",
  "Access-Control-Expose-Headers": "Content-Disposition, Content-Length",
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...corsHeaders },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (url.pathname === "/health" && request.method === "GET") {
      return json({ ok: true, service: "SOMRAT ALL-IN-ONE VIDEO DOWNLOADER API", gateway: "Cloudflare Worker" });
    }

    if (!url.pathname.startsWith("/api/")) {
      return json({ success: false, error: "Route not found. See /health and /api/info." }, 404);
    }

    if (!env.API_KEY || !env.RAILWAY_API_URL) {
      return json({ success: false, error: "Worker secrets are not configured." }, 503);
    }

    const supplied = request.headers.get("x-api-key") || "";
    if (supplied !== env.API_KEY) {
      return json({ success: false, error: "Invalid or missing API key." }, 401);
    }

    const target = new URL(url.pathname + url.search, env.RAILWAY_API_URL);
    const headers = new Headers(request.headers);
    headers.set("x-api-key", env.API_KEY);
    headers.delete("host");
    headers.delete("content-length");

    const upstream = await fetch(target.toString(), {
      method: request.method,
      headers,
      body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
      redirect: "manual",
    });

    const responseHeaders = new Headers(upstream.headers);
    for (const [key, value] of Object.entries(corsHeaders)) responseHeaders.set(key, value);
    responseHeaders.set("Cache-Control", "no-store");

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  },
};

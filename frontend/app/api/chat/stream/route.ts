// Streaming proxy for the chatbot (2026-07-05). The generic /api/:path*
// rewrite BUFFERS responses, so SSE arrived as one block. App routes take
// precedence over rewrites, and a Route Handler passes the upstream body
// through chunk-by-chunk — true ChatGPT-style streaming, including via the
// Cloudflare tunnel ("no-transform").
export const dynamic = "force-dynamic";

const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8080";

export async function POST(req: Request) {
  const bodyText = await req.text();
  let useV3 = false;
  try {
    const bodyObj = JSON.parse(bodyText);
    useV3 = !!bodyObj.v3;
  } catch (e) {}

  const targetAPI = useV3 ? "http://localhost:8300" : API;
  const targetPath = useV3 ? "/api/v3/chat/stream" : "/api/chat/stream";

  const upstream = await fetch(`${targetAPI}${targetPath}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: bodyText,
    signal: req.signal, // client Stop button aborts the backend generation
  });

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}

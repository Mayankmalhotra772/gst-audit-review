import { NextRequest, NextResponse } from "next/server";

// HTTP Basic Auth for the public demo tunnel (2026-07-06).
// Credentials via env (BASIC_AUTH_USER / BASIC_AUTH_PASS in .env.local),
// with the demo defaults below. Covers pages AND /api/* (rewrites included),
// so the FastAPI proxy is not reachable unauthenticated through the tunnel.
// SSE note: the browser attaches the cached Authorization header to
// same-origin fetch() streams automatically — chat streaming keeps working.
const USER = process.env.BASIC_AUTH_USER || "admin";
const PASS = process.env.BASIC_AUTH_PASS || "DEMO_2026_1";

export function middleware(req: NextRequest) {
  const auth = req.headers.get("authorization");
  if (auth?.startsWith("Basic ")) {
    try {
      const [u, p] = atob(auth.slice(6)).split(":");
      if (u === USER && p === PASS) return NextResponse.next();
    } catch {
      /* fall through to 401 */
    }
  }
  return new NextResponse("Authentication required", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="GST Audit Review (demo)"' },
  });
}

export const config = {
  // Everything except Next's static assets (they carry no data).
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};

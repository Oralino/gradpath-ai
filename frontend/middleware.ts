import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Per-request CSP nonce (T-030). Next.js requires a unique nonce per response for inline
// scripts (hydration, chunks, error overlay). The nonce is generated here and applied to
// the CSP header value (replacing {NONCE}) and to the script/style elements via the
// Next.js built-in nonce support (next/script, but we use inline scripts in layout.tsx).
// We also inject the nonce into the response headers so the browser can verify it.

const CSP_HEADER_KEY = process.env.CSP_REPORT_ONLY === "false"
  ? "Content-Security-Policy"
  : "Content-Security-Policy-Report-Only";

const CSP_DIRECTIVES_TEMPLATE = [
  "default-src 'self'",
  "script-src 'nonce-{NONCE}' 'strict-dynamic'",
  "style-src 'nonce-{NONCE}'",
  "img-src 'self' data:",
  "font-src 'self'",
  "connect-src 'self' http://localhost:* http://127.0.0.1:* http://[::1]:*",
  "frame-src 'none'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

// Generate a cryptographically random nonce (base64, 16 bytes = 128 bits)
function generateNonce(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  // Base64 encode without padding, replace +/ with -_ for URL safety (CSP allows base64)
  return btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

export function middleware(_request: NextRequest) {
  const nonce = generateNonce();
  const cspValue = CSP_DIRECTIVES_TEMPLATE.replace("{NONCE}", nonce);

  const response = NextResponse.next();

  // Set the CSP header with the actual nonce
  response.headers.set(CSP_HEADER_KEY, cspValue);

  // Make the nonce available to the page via a header; the layout script reads it
  // and applies it to the inline theme-init.js script tag via the nonce attribute.
  response.headers.set("x-csp-nonce", nonce);

  return response;
}

// Run on all routes except static assets and API routes (which are proxied)
export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|robots.txt|sitemap.xml|theme-init.js|api/).*)",
  ],
};
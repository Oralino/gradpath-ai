import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

import {
  CLIENT_IP_HEADER,
  NONCE_HEADER,
  PROXY_SECRET_HEADER,
  config,
  forwardHeaders,
  proxy,
  usableSecret,
  visitorAddress,
} from "./proxy";

const SECRET = "proxy-secret-for-tests-QQQQQQQQQQQQQQQQQQQQ";

describe("visitorAddress", () => {
  it("takes the rightmost X-Forwarded-For entry, the one the platform added", () => {
    expect(visitorAddress(new Headers({ "x-forwarded-for": "198.51.100.7" }))).toBe(
      "198.51.100.7",
    );
    expect(
      visitorAddress(new Headers({ "x-forwarded-for": "6.6.6.6, 198.51.100.7" })),
    ).toBe("198.51.100.7");
  });

  it("gives null when the header is missing, empty or oversized", () => {
    expect(visitorAddress(new Headers())).toBeNull();
    expect(visitorAddress(new Headers({ "x-forwarded-for": " , " }))).toBeNull();
    expect(visitorAddress(new Headers({ "x-forwarded-for": "x".repeat(65) }))).toBeNull();
  });
});

describe("forwardHeaders", () => {
  it("adds the visitor address and the secret when both exist", () => {
    const out = forwardHeaders(new Headers({ "x-forwarded-for": "198.51.100.7" }), SECRET);
    expect(out.get(CLIENT_IP_HEADER)).toBe("198.51.100.7");
    expect(out.get(PROXY_SECRET_HEADER)).toBe(SECRET);
  });

  it("drops copies a browser sent, so a visitor can't vouch for itself", () => {
    const forged = new Headers({
      "x-forwarded-for": "198.51.100.7",
      [CLIENT_IP_HEADER]: "6.6.6.6",
      [PROXY_SECRET_HEADER]: "a guess",
    });
    const withSecret = forwardHeaders(forged, SECRET);
    expect(withSecret.get(CLIENT_IP_HEADER)).toBe("198.51.100.7");
    expect(withSecret.get(PROXY_SECRET_HEADER)).toBe(SECRET);
    const withoutSecret = forwardHeaders(forged, undefined);
    expect(withoutSecret.get(CLIENT_IP_HEADER)).toBeNull();
    expect(withoutSecret.get(PROXY_SECRET_HEADER)).toBeNull();
  });

  it("still sends the secret without an address, so the API doesn't refuse the visitor", () => {
    const out = forwardHeaders(new Headers(), SECRET);
    expect(out.get(CLIENT_IP_HEADER)).toBeNull();
    expect(out.get(PROXY_SECRET_HEADER)).toBe(SECRET);
  });

  it("keeps the other request headers", () => {
    const out = forwardHeaders(
      new Headers({ "x-forwarded-for": "198.51.100.7", origin: "https://site.example" }),
      SECRET,
    );
    expect(out.get("origin")).toBe("https://site.example");
  });
});

describe("usableSecret", () => {
  it("accepts the API's shape and trims surrounding whitespace", () => {
    expect(usableSecret(SECRET)).toBe(SECRET);
    expect(usableSecret(` ${SECRET}\n`)).toBe(SECRET);
  });

  it("treats missing, short or badly pasted values as unset, never logging them", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      for (const raw of [undefined, "", "short", `${SECRET} with spaces`, `${SECRET}\nX`, `${SECRET}é`]) {
        expect(usableSecret(raw)).toBeUndefined();
      }
      for (const call of warn.mock.calls) {
        expect(String(call)).not.toContain(SECRET);
      }
    } finally {
      warn.mockRestore();
    }
  });
});

describe("proxy", () => {
  it("matches /api and pages, excluding static assets", () => {
    expect(config.matcher).toContain("/api/:path*");
    const pages = config.matcher.find((m) => m !== "/api/:path*") ?? "";
    for (const name of ["_next/static", "_next/image", "favicon.ico", "icon.svg", "robots.txt", "sitemap.xml", "theme-init.js"]) {
      expect(pages).toContain(name);
    }
  });

  it("leaves the proxy secret and nonce handling separate for /api", () => {
    process.env.PROXY_SHARED_SECRET = SECRET;
    try {
      const response = proxy(
        new NextRequest("https://site.example/api/health", {
          headers: { "x-forwarded-for": "198.51.100.7" },
        }),
      );
      expect(response.headers.get("x-middleware-request-" + PROXY_SECRET_HEADER)).toBe(SECRET);
      expect(response.headers.get("x-middleware-request-" + CLIENT_IP_HEADER)).toBe("198.51.100.7");
      expect(response.headers.get("x-middleware-request-" + NONCE_HEADER)).toBeNull();
      expect(response.headers.get("content-security-policy")).toBeNull();
      expect(response.headers.get("content-security-policy-report-only")).toBeNull();
    } finally {
      delete process.env.PROXY_SHARED_SECRET;
    }
  });

  describe("CSP on pages", () => {
    const page = () => proxy(new NextRequest("https://site.example/"));
    afterEach(() => {
      delete process.env.CSP_REPORT_ONLY;
      vi.unstubAllEnvs();
    });

    it("enforces by default", () => {
      const r = page();
      expect(r.headers.get("content-security-policy")).toContain("script-src");
      expect(r.headers.get("content-security-policy-report-only")).toBeNull();
    });

    it("switches to report-only when CSP_REPORT_ONLY is true, read per request", () => {
      process.env.CSP_REPORT_ONLY = "true";
      const r = page();
      expect(r.headers.get("content-security-policy-report-only")).toContain("script-src");
      expect(r.headers.get("content-security-policy")).toBeNull();
    });

    it("replaces every {NONCE} with the request's nonce", () => {
      const r = page();
      const nonce = r.headers.get("x-middleware-request-" + NONCE_HEADER) ?? "";
      const csp = r.headers.get("content-security-policy") ?? "";
      expect(csp).not.toContain("{NONCE}");
      expect(csp).toContain(`script-src 'nonce-${nonce}'`);
      expect(csp).toContain(`style-src 'nonce-${nonce}'`);
    });

    it("uses a different nonce for each request", () => {
      const nonces = new Set(
        Array.from({ length: 20 }, () => page().headers.get("x-middleware-request-" + NONCE_HEADER)),
      );
      expect(nonces.size).toBe(20);
    });

    it("forwards the nonce and CSP on the request for headers() and Next", () => {
      const r = page();
      const nonce = r.headers.get("x-middleware-request-" + NONCE_HEADER);
      expect(nonce).toBeTruthy();
      expect(r.headers.get("x-middleware-request-content-security-policy")).toContain(
        `'nonce-${nonce}'`,
      );
    });

    it("sends no CSP and no nonce from the dev server only (T-039)", () => {
      vi.stubEnv("NODE_ENV", "development");
      const dev = page();
      expect(dev.headers.get("content-security-policy")).toBeNull();
      expect(dev.headers.get("content-security-policy-report-only")).toBeNull();
      expect(dev.headers.get("x-middleware-request-content-security-policy")).toBeNull();
      expect(dev.headers.get("x-middleware-request-" + NONCE_HEADER)).toBeNull();
      // CSP_REPORT_ONLY doesn't bring it back in dev either.
      process.env.CSP_REPORT_ONLY = "true";
      expect(page().headers.get("content-security-policy-report-only")).toBeNull();
      // A production build keeps enforcing, even when the page is opened on localhost.
      vi.stubEnv("NODE_ENV", "production");
      delete process.env.CSP_REPORT_ONLY;
      const local = proxy(new NextRequest("http://localhost:3000/"));
      expect(local.headers.get("content-security-policy")).toContain("script-src");
      expect(local.headers.get("content-security-policy-report-only")).toBeNull();
    });

    it("never puts the nonce header on the response itself", () => {
      expect(page().headers.get(NONCE_HEADER)).toBeNull();
    });

    it("connect-src allows only self and IPv4/hostname loopback (no invalid [::1] source)", () => {
      const csp = page().headers.get("content-security-policy") ?? "";
      const connect = csp.split("; ").find((d) => d.startsWith("connect-src ")) ?? "";
      expect(connect).toBe("connect-src 'self' http://localhost:* http://127.0.0.1:*");
      expect(csp).not.toContain("[::1]");
    });
  });

  it("never puts the secret on the response the browser gets", () => {
    process.env.PROXY_SHARED_SECRET = SECRET;
    try {
      const response = proxy(
        new NextRequest("https://site.example/api/health", {
          headers: { "x-forwarded-for": "198.51.100.7" },
        }),
      );
      // Next carries forwarded request headers in internal x-middleware-* fields that it strips
      // before replying; none of the plain response headers may hold the secret.
      const visible = [...response.headers.entries()].filter(
        ([name]) => !name.startsWith("x-middleware-"),
      );
      expect(visible.some(([, value]) => value.includes(SECRET))).toBe(false);
      expect(response.headers.get(PROXY_SECRET_HEADER)).toBeNull();
    } finally {
      delete process.env.PROXY_SHARED_SECRET;
    }
  });
});

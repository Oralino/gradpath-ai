import type { Metadata } from "next";
import { headers } from "next/headers";
import { Atkinson_Hyperlegible_Next } from "next/font/google";
import Script from "next/script";
import { SignInNotice } from "@/components/SignInNotice";
import { SiteHeader } from "@/components/SiteHeader";
import { SourcesDate } from "@/components/SourcesDate";
import { WakeScreen } from "@/components/WakeScreen";
import { ServerInfoProvider } from "@/lib/serverInfo";
import "./globals.css";

// Self-hosted at build time by next/font: no request to Google from the visitor's browser.
// next/font has no metric overrides for this family, so it can't build a size-matched fallback;
// say so explicitly and fall back to the system stack.
const atkinson = Atkinson_Hyperlegible_Next({
  variable: "--font-atkinson",
  subsets: ["latin"],
  display: "swap",
  adjustFontFallback: false,
  fallback: ["ui-sans-serif", "system-ui", "sans-serif"],
});

export const metadata: Metadata = {
  title: "GradPath",
  description:
    "Preparation plans and cited answers for new-grad full-stack software engineering roles, from a curated knowledge base.",
};

// Root layout: theme script, skip link, header, main, footer (DESIGN.md, Screens and
// Accessibility), under the cold-start cover (WakeScreen, T-028). suppressHydrationWarning on <html> only: theme-init.js may set data-theme
// before React hydrates, which is expected.
// The CSP nonce (T-030) is injected by proxy.ts via the x-csp-nonce request header; we read it here and
// apply it to the theme-init.js script tag so it passes the nonce check.
// next/script with strategy="beforeInteractive" runs before hydration, same as the old sync script.
export default async function RootLayout({ children }: LayoutProps<"/">) {
  const headersList = await headers();
  const nonce = headersList.get("x-csp-nonce") ?? "";

  return (
    <html lang="en" className={`${atkinson.variable} motion-safe:scroll-smooth`} suppressHydrationWarning>
      <head>
        {nonce ? (
          <Script
            src="/theme-init.js"
            nonce={nonce}
            strategy="beforeInteractive"
          />
        ) : (
          // Fallback: when the proxy doesn't run (e.g., static export), omit nonce.
          // This path shouldn't happen in production but keeps the page working.
          <Script src="/theme-init.js" strategy="beforeInteractive" />
        )}
      </head>
      <body className="flex min-h-screen flex-col bg-paper font-sans text-body text-ink antialiased">
        <ServerInfoProvider>
          <WakeScreen>
            {/* Inside the cover's inert wrapper: unreachable while the server wakes (T-028). */}
            <a
              href="#main"
              className="sr-only rounded-md bg-surface px-3 py-2 text-label text-ink focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-20"
            >
              Skip to main content
            </a>
            <SiteHeader />
            <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-4 py-12 sm:px-6 lg:px-8">
              <SignInNotice />
              {children}
            </main>
            <footer className="border-t border-rule">
              <p className="mx-auto w-full max-w-5xl px-4 py-6 text-meta text-ink-muted sm:px-6 lg:px-8">
                <SourcesDate />
                Preparation support only, not a hiring prediction · Answers can be wrong: check the
                sources.
              </p>
            </footer>
          </WakeScreen>
        </ServerInfoProvider>
      </body>
    </html>
  );
}

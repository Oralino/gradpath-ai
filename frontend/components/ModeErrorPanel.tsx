"use client";

// Result-slot panels for the mode-rule errors a model route can return (DESIGN.md, States
// (new elements)): 429 from the visitor's Anthropic limit or our per-IP limits (info panel with
// the Retry-After wait; the key stays set) and 503 signin_unavailable / retrieval_unavailable (the
// server isn't set up: neutral panel with the server's fixed text, T-034). Used by Assistant,
// JobAnalysisView and PlanView; they check isModeError() first.
// A 401 never shows here: the live panel reopens and says it.

import type { Ref } from "react";
import { RetryAfter } from "@/components/RetryAfter";
import { StatusPanel } from "@/components/StatusPanel";
import type { ApiError } from "@/lib/api";
import { useCountdown } from "@/lib/useCountdown";

export function isModeError(error: ApiError): boolean {
  return (
    (error.kind === "rate_limited" && (error.code === "rate_limited" || error.code === "key_rate_limited")) ||
    isNotSetUp(error)
  );
}

// 503 with a "not set up" code: the server lacks sign-in settings or the knowledge base.
function isNotSetUp(error: ApiError): boolean {
  return error.code === "signin_unavailable" || error.code === "retrieval_unavailable";
}

export function ModeErrorPanel({ error, headingRef }: { error: ApiError; headingRef?: Ref<HTMLHeadingElement> }) {
  if (isNotSetUp(error)) {
    return (
      <StatusPanel tone="neutral" heading="Not set up on this server" headingRef={headingRef}>
        <p>{error.message}</p>
      </StatusPanel>
    );
  }
  return <RateLimitPanel error={error} headingRef={headingRef} />;
}

// Own component so the countdown restarts with every new error (the screens clear the error on
// each new request, which remounts this).
function RateLimitPanel({ error, headingRef }: { error: ApiError; headingRef?: Ref<HTMLHeadingElement> }) {
  const { remaining } = useCountdown(error.retryAfter);
  return (
    <StatusPanel tone="info" heading="Rate limit reached" headingRef={headingRef}>
      <p>{error.message}</p>
      <RetryAfter retryAfter={error.retryAfter} remaining={remaining} action="try again" />
    </StatusPanel>
  );
}

"use client";

// The one-paragraph mode note under each model screen's intro (DESIGN.md, "Mode note"): a fact
// about the site, not a result status. Used by Assistant, JobAnalysisView and PlanView. Nothing in
// local mode or while health loads. Live: the sign-in text, or "not set up" when the server has no
// model features (T-034). The same text on every screen, so it takes no screen prop.

import Link from "next/link";
import { textButton } from "@/components/buttonStyles";
import { useServerInfo } from "@/lib/serverInfo";

export function ModeNote() {
  const info = useServerInfo();
  if (info.status !== "ready" || info.mode === "local") return null;
  const search = (
    <Link href="/search" className={textButton}>
      search the sources
    </Link>
  );
  const body = info.modelsEnabled ? (
    <>
      Live mode: sign in with GitHub, then use your own Anthropic API key or a model on your computer. Without them
      you can still {search}.
    </>
  ) : (
    <>
      This server is not set up for model features yet, so Ask, job analysis, plans and resume import are
      unavailable. You can still edit your profile{info.searchEnabled ? <> and {search}</> : null}.
    </>
  );
  return (
    <p id="mode-note" className="max-w-3xl text-small text-ink-muted">
      {body}
    </p>
  );
}

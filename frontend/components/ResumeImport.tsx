"use client";

import { useEffect, useRef, useState } from "react";
import { CharCount } from "@/components/CharCount";
import { OctagonIcon } from "@/components/icons";
import { isModeError, ModeErrorPanel } from "@/components/ModeErrorPanel";
import { ProviderPicker } from "@/components/ProviderPicker";
import { LocalModelButton, ProviderStrip, SetupRow } from "@/components/ProviderSetup";
import { isRelayProblem, isRelayWorking, RelayProblem, RelayProgress } from "@/components/RelayRunView";
import { StatusPanel } from "@/components/StatusPanel";
import { secondaryButton } from "@/components/buttonStyles";
import { api, ApiError } from "@/lib/api";
import { charCount } from "@/lib/charCount";
import { formatElapsed } from "@/lib/formatElapsed";
import { openDialog } from "@/lib/providerSession";
import { useProviderRoute } from "@/lib/useProviderRoute";
import { useRelayRun } from "@/lib/useRelayRun";
import { useServerInfo } from "@/lib/serverInfo";
import type { ResumeImport as ResumeImportResult } from "@/lib/types";

const RESUME_MIN = 100;
const RESUME_MAX = 15000;
export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;
const ALLOWED_EXT = /\.(pdf|docx)$/i;

// "Fill from a resume" disclosure (DESIGN.md, Screens 4; T-031, T-032). Used by ProfileForm,
// which applies the result. Primary path uploads a PDF/DOCX once to POST /api/profile/extract-text
// (memory-only on the server) and feeds the extracted text to POST /api/profile/from-resume
// (Claude / local backend) or POST /api/relay/runs with kind "resume" (Ollama / llama.cpp).
// "Or paste resume text" stays available as a fallback. Neither file contents nor resume text are
// ever written to browser storage or console logs, and both inputs are cleared after extraction.
export function ResumeImport({
  hasUnsavedEdits,
  onImported,
}: {
  hasUnsavedEdits: boolean;
  onImported: (result: ResumeImportResult) => void;
}) {
  const info = useServerInfo();
  const setup = useProviderRoute();
  const relay = useRelayRun();
  const [text, setText] = useState("");
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [pasteError, setPasteError] = useState<string | null>(null);
  const [truncationNote, setTruncationNote] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<ApiError | null>(null);
  const [canRetryPaste, setCanRetryPaste] = useState(false);
  const [pending, setPending] = useState<ResumeImportResult | null>(null);

  const controllerRef = useRef<AbortController | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);
  const handledRelayRef = useRef<ResumeImportResult | null>(null);

  // Elapsed-time ticker while a direct request runs; not announced.
  useEffect(() => {
    if (!loading) return;
    const id = window.setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [loading]);

  // Abort a request still in flight when the screen unmounts.
  useEffect(
    () => () => {
      controllerRef.current?.abort();
    },
    [],
  );

  // Consume a finished relay resume once: clear the textarea/file state, ask before replacing unsaved edits.
  const { reset: resetRelay } = relay;
  const relayResult = relay.phase === "done" ? relay.resume : null;
  useEffect(() => {
    if (!relayResult || handledRelayRef.current === relayResult) return;
    handledRelayRef.current = relayResult;
    resetRelay();
    /* eslint-disable react-hooks/set-state-in-effect */
    setText(""); // the resume text does not linger in the page
    setSelectedFile(null);
    if (fileRef.current) fileRef.current.value = "";
    if (hasUnsavedEdits) {
      setPending(relayResult);
      dialogRef.current?.showModal();
    } else {
      onImported(relayResult);
    }
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [relayResult, hasUnsavedEdits, onImported, resetRelay]);

  async function runProfileExtraction(resumeText: string, controller: AbortController) {
    if (setup.route === "relay") {
      setLoading(false);
      if (controllerRef.current === controller) controllerRef.current = null;
      void relay.start({ kind: "resume", request: { resume_text: resumeText } });
      return;
    }
    const result = await api.importResume({ resume_text: resumeText }, controller.signal);
    if (controller.signal.aborted) return;
    setText(""); // the resume text does not linger in the page
    setSelectedFile(null);
    if (fileRef.current) fileRef.current.value = "";
    if (hasUnsavedEdits) {
      setPending(result);
      dialogRef.current?.showModal();
    } else {
      onImported(result);
    }
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || loading || isRelayWorking(relay.phase)) return;
    setFileError(null);
    setPasteError(null);
    setError(null);
    setCanRetryPaste(false);
    setTruncationNote(null);
    relay.reset();

    if (!ALLOWED_EXT.test(file.name)) {
      setFileError("Only PDF (.pdf) and Word (.docx) files are supported.");
      setSelectedFile(null);
      e.target.value = "";
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setFileError("This file is over the 2 MB limit. Try a smaller file or paste the text instead.");
      setSelectedFile(null);
      e.target.value = "";
      return;
    }

    setSelectedFile(file.name);
    setElapsed(0);
    const controller = new AbortController();
    controllerRef.current = controller;
    setLoading(true);
    try {
      const extracted = await api.extractResumeText(file, controller.signal);
      if (controller.signal.aborted) return;
      if (fileRef.current) fileRef.current.value = "";
      if (extracted.truncated) {
        setTruncationNote(
          `Your file was over ${RESUME_MAX.toLocaleString("en-US")} characters, so only the first ${RESUME_MAX.toLocaleString("en-US")} characters were read.`,
        );
      }
      await runProfileExtraction(extracted.text, controller);
    } catch (caught) {
      if (controller.signal.aborted) return;
      setSelectedFile(null);
      if (fileRef.current) fileRef.current.value = "";
      if (caught instanceof ApiError && caught.kind === "auth") return;
      setError(
        caught instanceof ApiError
          ? caught
          : new ApiError("server", null, "Something went wrong on the server. Nothing was saved. Try again."),
      );
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setLoading(false);
      }
    }
  }

  // Check the length locally (same code-point counts as the backend), then send one request.
  async function extract() {
    if (loading || isRelayWorking(relay.phase)) return;
    setFileError(null);
    setTruncationNote(null);
    const len = charCount(text.trim());
    if (len < RESUME_MIN) {
      setPasteError(`The resume text needs at least ${RESUME_MIN} characters.`);
      setError(null);
      relay.reset();
      return;
    }
    if (len > RESUME_MAX) {
      setPasteError(`The resume text is over the ${RESUME_MAX.toLocaleString("en-US")} character limit.`);
      setError(null);
      relay.reset();
      return;
    }
    setPasteError(null);
    setError(null);
    setCanRetryPaste(true);
    if (setup.route === "relay") {
      void relay.start({ kind: "resume", request: { resume_text: text.trim() } });
      return;
    }
    relay.reset();
    setElapsed(0);
    const controller = new AbortController();
    controllerRef.current = controller;
    setLoading(true);
    try {
      await runProfileExtraction(text.trim(), controller);
    } catch (caught) {
      if (controller.signal.aborted) return; // Stop waiting: quiet
      if (caught instanceof ApiError && caught.kind === "auth") return; // the setup row and dialog say what to fix
      setError(
        caught instanceof ApiError
          ? caught
          : new ApiError("server", null, "Something went wrong on the server. Nothing was saved. Try again."),
      );
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setLoading(false);
      }
    }
  }

  function stopWaiting() {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setLoading(false);
    setSelectedFile(null);
    if (fileRef.current) fileRef.current.value = "";
    textRef.current?.focus();
  }

  function decide(replace: boolean) {
    dialogRef.current?.close();
    const result = pending;
    setPending(null);
    if (replace && result) onImported(result);
  }

  // Hooks above run in every mode; what shows depends on the server's mode (DESIGN.md, Local and live
  // modes): nothing while health loads, a note when live without model features (T-034), SetupRow in
  // live mode until a provider is set.
  if (info.status === "loading") return null;
  if (setup.notSetUp) {
    return (
      <p className="rounded-md border border-rule bg-surface p-4 text-small text-ink-muted">
        Importing a resume needs a model, and this server is not set up for model features yet. Fill the form by
        hand, or load the sample profile.
      </p>
    );
  }

  const working = loading || isRelayWorking(relay.phase);
  const busy = error?.kind === "busy";
  const count = charCount(text);
  const fileDescribedBy = ["resume-file-help", fileError ? "resume-file-error" : ""].filter(Boolean).join(" ");
  const pasteDescribedBy = ["resume-help", "resume-count", pasteError ? "resume-error" : ""].filter(Boolean).join(" ");

  return (
    <details className="rounded-md border border-rule bg-surface p-4">
      <summary className="cursor-pointer text-label text-link">Fill from a resume</summary>
      <div className="mt-3 space-y-3">
        <ProviderStrip />
        <p id="resume-help" className="text-small text-ink-muted">
          Contact details are dropped. Your resume is read once and not stored.
        </p>

        {setup.needsSetup ? (
          <SetupRow />
        ) : (
          <div className="space-y-3">
            <div className="space-y-2 rounded-md border border-dashed border-line bg-sunken/40 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="resume-file" className="text-label">
                  Upload resume (PDF or DOCX)
                </label>
                {setup.localMode && setup.route !== "relay" && <LocalModelButton />}
              </div>
              <input
                id="resume-file"
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                disabled={working}
                onChange={(e) => void handleFileChange(e)}
                aria-invalid={fileError ? true : undefined}
                aria-describedby={fileDescribedBy}
                className="block w-full text-small text-ink file:mr-3 file:cursor-pointer file:rounded-md file:border file:border-line file:bg-surface file:px-3 file:py-1.5 file:text-label file:text-ink hover:file:bg-sunken disabled:opacity-50"
              />
              <p id="resume-file-help" className="text-meta text-ink-muted">
                PDF (.pdf) or Word (.docx), up to 2 MB. Text is extracted in memory and sent to your chosen model.
              </p>
              {selectedFile && (
                <p className="text-meta text-ink">
                  Selected: <span className="font-medium">{selectedFile}</span>
                </p>
              )}
              {fileError && (
                <p id="resume-file-error" className="flex items-center gap-1 text-meta text-stopped">
                  <OctagonIcon size={14} />
                  {fileError}
                </p>
              )}
            </div>

            {loading && (
              <div className="flex flex-wrap items-center gap-3">
                <p className="text-small text-ink-muted">
                  Reading your resume... <span className="tabular-nums">{formatElapsed(elapsed)}</span>
                </p>
                <button type="button" className={secondaryButton} onClick={stopWaiting}>
                  Stop waiting
                </button>
              </div>
            )}

            <details className="rounded-md border border-rule p-3">
              <summary className="cursor-pointer text-label text-link">Or paste resume text</summary>
              <div className="mt-3 space-y-2">
                <div className="space-y-1">
                  <label htmlFor="resume-text" className="text-label">
                    Resume text
                  </label>
                  <textarea
                    id="resume-text"
                    ref={textRef}
                    rows={8}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    aria-invalid={pasteError ? true : undefined}
                    aria-describedby={pasteDescribedBy}
                    className={`w-full rounded-md border bg-surface px-3 py-2 text-body ${pasteError ? "border-stopped" : "border-line"}`}
                  />
                  {pasteError && (
                    <p id="resume-error" className="flex items-center gap-1 text-meta text-stopped">
                      <OctagonIcon size={14} />
                      {pasteError}
                    </p>
                  )}
                  <CharCount id="resume-count" value={count} max={RESUME_MAX} />
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <button type="button" className={secondaryButton} disabled={working} onClick={() => void extract()}>
                    Extract profile
                  </button>
                </div>
              </div>
            </details>
          </div>
        )}

        {truncationNote && <p className="text-meta text-ink-muted">{truncationNote}</p>}

        {error && isModeError(error) && <ModeErrorPanel error={error} />}
        {error && !isModeError(error) && (
          <StatusPanel tone={busy ? "info" : "stopped"} heading={busy ? "The server is busy." : "The request failed"}>
            <p>{error.message}</p>
            {canRetryPaste && (
              <button type="button" className={secondaryButton} onClick={() => void extract()}>
                Try again
              </button>
            )}
          </StatusPanel>
        )}
        {isRelayWorking(relay.phase) && <RelayProgress run={relay} />}
        {isRelayProblem(relay) && (
          <RelayProblem
            run={relay}
            onRetry={() => (canRetryPaste ? void extract() : fileRef.current?.click())}
            onChangeModel={() => openDialog()}
          />
        )}
        <div aria-live="polite" className="sr-only">
          {relay.announcement}
        </div>
      </div>

      {(setup.liveMode || setup.localMode) && <ProviderPicker mode={setup.liveMode ? "live" : "local"} />}

      <dialog
        ref={dialogRef}
        aria-labelledby="replace-title"
        className="rounded-md border border-line bg-surface p-6 text-ink backdrop:bg-black/50"
        onClose={() => setPending(null)}
      >
        <div className="space-y-4">
          <h2 id="replace-title" className="text-heading">
            Replace your current profile with the one from your resume?
          </h2>
          <div className="flex flex-wrap justify-end gap-3">
            <button type="button" className={secondaryButton} onClick={() => decide(false)}>
              Keep current
            </button>
            <button type="button" className={secondaryButton} onClick={() => decide(true)}>
              Replace
            </button>
          </div>
        </div>
      </dialog>
    </details>
  );
}

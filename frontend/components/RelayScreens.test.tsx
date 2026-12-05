import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Assistant } from "@/components/Assistant";
import { JobAnalysisView } from "@/components/JobAnalysisView";
import { ModeBadge } from "@/components/ModeBadge";
import { PlanView } from "@/components/PlanView";
import { ProfileForm } from "@/components/ProfileForm";
import { planResult } from "@/components/planFixtures";
import { inMode, json, routeFetch } from "@/components/serverFixtures";
import { resetForTests, setKey, setSignIn } from "@/lib/liveSession";
import { confirmClaude, confirmLocal, resetProviderForTests, setConnection } from "@/lib/providerSession";
import { RELAY_UNREADABLE } from "@/lib/useRelayRun";
import type { AssistResponse, JobAnalysis, RelayRunStatus, ResumeImport } from "@/lib/types";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

const LATER = new Date(Date.now() + 3_600_000).toISOString();
const RUN = "run-1";
const POSTING = "p".repeat(80);
const RESUME_MARKER = "UNIQUE-RELAY-RESUME";
const RESUME_TEXT = `${RESUME_MARKER} ${"r".repeat(140)}`;
const LEGACY = ["/api/assist", "/api/jobs/analyze", "/api/career/runs", "/api/career/prepare", "/api/chat", "/api/profile/from-resume"];

const RESUME_IMPORTED: ResumeImport = {
  profile: {
    education: "BSc via relay",
    skills: ["Go", "SQL"],
    coursework: [],
    projects: [{ name: "Relay App", description: "Built locally", technologies: ["Go"] }],
    experience: [],
    weekly_hours: null,
    timeline_weeks: null,
  },
  notes: ["Kept the top skills."],
};

const JOB: JobAnalysis = {
  title: "Relay Backend Engineer",
  seniority: "new_grad",
  responsibilities: [],
  overview: null,
  requirements: [],
  stats: { requirements: 0 },
};

const ASK: AssistResponse = {
  decision: {
    route: "traditional_rag",
    action: "run",
    kind: "knowledge_question",
    missing: [],
    reason: "A plain knowledge question.",
    requires_user_profile: false,
    requires_multi_step_workflow: false,
    decided_by: "rules",
  },
  outcome: "answered",
  message: null,
  answer: { question: "q", status: "answered", answer: "Answer from the relay.", citations: [], route: "traditional_rag", note: null },
  result: null,
};

function status(over: Partial<RelayRunStatus> = {}): RelayRunStatus {
  return { kind: "ask", status: "running", elapsed_s: 2, stages: [], revisions: 0, prompts: [], ask: null, job: null, plan: null, error: null, ...over };
}

// POST /api/relay/runs starts a run; GET /api/relay/runs/run-1 checks in; DELETE stops it.
function relayServer(poll: () => RelayRunStatus) {
  return routeFetch({
    "/api/relay/runs": () => json(202, { run_id: RUN }),
    [`/api/relay/runs/${RUN}`]: (init) =>
      init.method === "DELETE" ? new Response(null, { status: 204 }) : json(200, poll()),
  });
}

const calls = (fn: ReturnType<typeof relayServer>) => fn.mock.calls.map(([url]) => String(url));
const startBody = (fn: ReturnType<typeof relayServer>) => {
  const call = fn.mock.calls.find(([url, init]) => url === "/api/relay/runs" && (init as RequestInit).method === "POST");
  return JSON.parse((call?.[1] as RequestInit).body as string);
};
const neverLegacy = (fn: ReturnType<typeof relayServer>) =>
  expect(calls(fn).filter((url) => LEGACY.some((legacy) => url.startsWith(legacy)))).toEqual([]);

beforeEach(() => {
  resetForTests();
  resetProviderForTests();
  window.localStorage.clear();
  window.sessionStorage.clear();
  setSignIn(true, "octocat", LATER);
  setConnection("ollama", "http://localhost:11434", ["llama3.1:8b"]);
  confirmLocal("ollama");
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.localStorage.clear();
  window.sessionStorage.clear();
  resetForTests();
  resetProviderForTests();
});

const live = (node: React.ReactNode) => render(inMode(node, { mode: "live" }));

describe("Ask", () => {
  test("a confirmed local model: the strip shows, Ask starts a relay run of kind ask and never calls /api/assist", async () => {
    const fn = relayServer(() => status({ status: "done", ask: ASK }));
    live(<Assistant />);
    expect(screen.getByText("Using Ollama · llama3.1:8b on this computer, signed in as @octocat.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Set up live mode" })).toBeNull();
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "How do indexes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Answer from the relay.")).toBeTruthy();
    expect(startBody(fn)).toEqual({ kind: "ask", request: { message: "How do indexes work?" } });
    neverLegacy(fn);
  });

  test("an answer that prepared a plan renders the plan", async () => {
    relayServer(() =>
      status({ status: "done", ask: { ...ASK, outcome: "prepared", answer: null, result: planResult() } }),
    );
    live(<Assistant />);
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Prepare me for this role" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByRole("heading", { level: 2, name: "Preparation plan" })).toBeTruthy();
  });

  test("while it runs: the local-model view with Stop run from the start; Stop ends it and says so", async () => {
    const fn = relayServer(() => status());
    live(<Assistant />);
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "How do indexes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByRole("heading", { name: "Answering with your model" })).toBeTruthy();
    expect(screen.getByText(/It stops by itself after 15 minutes\./)).toBeTruthy();
    expect(screen.getByText(/Keep this tab open: the run stops if the page stops checking in for 90 s\./)).toBeTruthy();
    expect(screen.queryByText(/Usually 80-150 s/)).toBeNull();
    expect((screen.getByRole("button", { name: "Ask" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(await screen.findByRole("button", { name: "Stop run" }));
    expect(await screen.findByRole("heading", { name: "You stopped the run." })).toBeTruthy();
    expect(fn.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "DELETE")).toBe(true);
    expect((screen.getByLabelText("Your question") as HTMLTextAreaElement).value).toBe("How do indexes work?");
  });

  test("an unreadable reply: the server's text and Change model, which reopens the dialog", async () => {
    relayServer(() => status({ status: "failed", error: RELAY_UNREADABLE }));
    live(<Assistant />);
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "How do indexes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByRole("heading", { name: "Your model run stopped" })).toBeTruthy();
    expect(screen.getAllByText(RELAY_UNREADABLE).length).toBeGreaterThan(0); // the panel and the live region
    fireEvent.click(screen.getByRole("button", { name: "Change model" }));
    expect(screen.getByRole("dialog", { name: "Use live mode" })).toBeTruthy();
  });

  test("Change in the strip reopens the dialog with the choice kept", () => {
    relayServer(() => status());
    live(<Assistant />);
    fireEvent.click(screen.getByRole("button", { name: "Change" }));
    expect((screen.getByRole("radio", { name: /Ollama on this computer/ }) as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText("Connected to Ollama: 1 model.")).toBeTruthy();
  });

  test("local mode: a confirmed model sends through the relay too", async () => {
    const fn = relayServer(() => status({ status: "done", ask: ASK }));
    render(inMode(<Assistant />, { mode: "local" }));
    expect(screen.queryByRole("button", { name: "Use a model on this computer" })).toBeNull();
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "How do indexes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Answer from the relay.");
    neverLegacy(fn);
  });
});

describe("local mode without a confirmed model", () => {
  beforeEach(() => resetProviderForTests());

  test("a text button opens the dialog without the sign-in row, and Ask still uses the server's model", async () => {
    const fn = routeFetch({ "/api/assist": () => json(200, ASK) });
    render(inMode(<Assistant />, { mode: "local" }));
    fireEvent.click(screen.getByRole("button", { name: "Use a model on this computer" }));
    expect(screen.getByRole("radio", { name: /This server's model \(local mode\)/ })).toBeTruthy();
    expect(screen.queryByText(/Signed in as/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "How do indexes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Answer from the relay.");
    expect(calls(fn)).toContain("/api/assist");
    expect(calls(fn).some((url) => url.startsWith("/api/relay"))).toBe(false);
  });
});

describe("Analyse a job", () => {
  test("starts a relay run of kind job and shows the analysis", async () => {
    const fn = relayServer(() => status({ kind: "job", status: "done", job: JOB }));
    live(<JobAnalysisView />);
    fireEvent.change(screen.getByLabelText("Job posting"), { target: { value: POSTING } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse posting" }));
    expect(await screen.findByRole("heading", { level: 2, name: "Relay Backend Engineer" })).toBeTruthy();
    expect(startBody(fn)).toEqual({ kind: "job", request: { job_description: POSTING } });
    neverLegacy(fn);
  });

  test("the working view is titled for the posting", async () => {
    relayServer(() => status({ kind: "job" }));
    live(<JobAnalysisView />);
    fireEvent.change(screen.getByLabelText("Job posting"), { target: { value: POSTING } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse posting" }));
    expect(await screen.findByRole("heading", { name: "Reading the posting with your model" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Stop run" }));
  });
});

describe("Plan", () => {
  test("Build plan starts a relay run of kind plan with the posting, profile and corrections, and shows the plan", async () => {
    const fn = relayServer(() => status({ kind: "plan", status: "done", plan: planResult() }));
    live(<PlanView />);
    fireEvent.click(screen.getByRole("button", { name: "Use the sample posting" }));
    fireEvent.click(screen.getByRole("button", { name: "Use the sample profile (fictional)" }));
    fireEvent.click(screen.getByRole("button", { name: "Build plan" }));
    expect(await screen.findByRole("heading", { level: 2, name: "Preparation plan" })).toBeTruthy();
    const body = startBody(fn);
    expect(body.kind).toBe("plan");
    expect(body.request.corrections).toEqual([]);
    expect(body.request.profile.skills.length).toBeGreaterThan(0);
    expect(typeof body.request.job_description).toBe("string");
    neverLegacy(fn);
  });

  const usePlanInputs = () => {
    fireEvent.click(screen.getByRole("button", { name: "Use the sample posting" }));
    fireEvent.click(screen.getByRole("button", { name: "Use the sample profile (fictional)" }));
  };

  test("a model the server reports as under 7B can't build a plan, and the page says why", () => {
    const fn = relayServer(() => status({ kind: "plan" }));
    setConnection("ollama", "http://localhost:11434", ["llama3.2:3b"], new Map([["llama3.2:3b", 3.2]]));
    confirmLocal("ollama");
    live(<PlanView />);
    usePlanInputs();
    const build = screen.getByRole("button", { name: "Build plan" }) as HTMLButtonElement;
    expect(build.disabled).toBe(true);
    expect(
      screen.getByText("Plan needs a model of 7B or larger, and llama3.2:3b is 3.2B. Change the model or use a Claude key."),
    ).toBeTruthy();
    fireEvent.click(build);
    expect(calls(fn)).not.toContain("/api/relay/runs");
  });

  test("a 7B-or-larger model builds a plan with no size note; an unreported size builds with a note", async () => {
    setConnection("ollama", "http://localhost:11434", ["llama3.1:8b"], new Map([["llama3.1:8b", 8]]));
    confirmLocal("ollama");
    const { unmount } = live(<PlanView />);
    usePlanInputs();
    expect((screen.getByRole("button", { name: "Build plan" }) as HTMLButtonElement).disabled).toBe(false);
    expect(screen.queryByText(/didn't report the model's size/)).toBeNull();
    unmount();
    setConnection("ollama", "http://localhost:11434", ["llama3.1:8b"]);
    confirmLocal("ollama");
    live(<PlanView />);
    usePlanInputs();
    expect((screen.getByRole("button", { name: "Build plan" }) as HTMLButtonElement).disabled).toBe(false);
    expect(screen.getByText(/Your model server didn't report the model's size\. Plan works best with 7B or larger\./)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Build plan" }).getAttribute("aria-describedby")).toBe("build-size-note");
  });

  test("the working view lists the stages and the step the model is on", async () => {
    relayServer(() =>
      status({
        kind: "plan",
        stages: [
          { name: "analyze_job", state: "done" },
          { name: "analyze_profile", state: "running" },
          { name: "retrieve_knowledge", state: "waiting" },
        ],
      }),
    );
    live(<PlanView />);
    fireEvent.click(screen.getByRole("button", { name: "Use the sample posting" }));
    fireEvent.click(screen.getByRole("button", { name: "Use the sample profile (fictional)" }));
    fireEvent.click(screen.getByRole("button", { name: "Build plan" }));
    expect(await screen.findByText("Your model is working on step 2: Read your profile.")).toBeTruthy();
    expect(screen.getByRole("list", { name: "Stages" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Stop run" }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "You stopped the run." })).toBeTruthy());
  });
});

describe("the rest of the picker", () => {
  test("the header badge says Live: your model for a local model, and Live: your key for Claude", () => {
    render(inMode(<ModeBadge />, { mode: "live" }));
    expect(screen.getByText("Live: your model")).toBeTruthy();
    cleanup();
    resetProviderForTests();
    setKey("sk-ant-abc");
    confirmClaude();
    render(inMode(<ModeBadge />, { mode: "live" }));
    expect(screen.getByText("Live: your key")).toBeTruthy();
  });

  test("the key stays when a local model is chosen (decision 18); Claude is the route again after switching back", async () => {
    setKey("sk-ant-abc");
    const fn = routeFetch({ "/api/jobs/analyze": () => json(200, JOB) });
    live(<JobAnalysisView />);
    expect(screen.getAllByText(/Using Ollama/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Change" }));
    fireEvent.click(screen.getByRole("radio", { name: /Claude \(your API key\)/ }));
    fireEvent.click(screen.getByRole("button", { name: "Use live mode" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(await screen.findByText(/Live mode on, signed in as @octocat/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Job posting"), { target: { value: POSTING } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse posting" }));
    await screen.findByRole("heading", { level: 2, name: "Relay Backend Engineer" });
    expect(calls(fn)).toContain("/api/jobs/analyze");
  });

  test("Profile: live mode with no active provider shows Set up live mode offering Claude, Ollama, and llama.cpp / Strata", () => {
    resetProviderForTests();
    routeFetch({});
    live(<ProfileForm />);
    document.querySelector("details")!.open = true;
    expect(screen.queryByRole("button", { name: "Extract profile" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Set up live mode" }));
    const dialog = screen.getByRole("dialog", { name: "Use live mode" });
    expect(within(dialog).getByRole("radio", { name: /Claude \(your API key\)/ })).toBeTruthy();
    expect(within(dialog).getByRole("radio", { name: /Ollama on this computer/ })).toBeTruthy();
    expect(within(dialog).getByRole("radio", { name: /llama\.cpp \/ Strata on this computer/ })).toBeTruthy();
  });

  test.each([
    ["ollama", "http://localhost:11434", "llama3.1:8b", "Ollama"],
    ["llamacpp", "http://localhost:9931/v1", "qwen2.5-7b", "llama.cpp / Strata"],
  ] as const)(
    "Profile: %s extracts via POST /api/relay/runs (kind resume), fills the profile, clears the textarea, and never stores resume text",
    async (server, base, model, label) => {
      resetProviderForTests();
      setConnection(server, base, [model]);
      confirmLocal(server);
      const fn = relayServer(() => status({ kind: "resume", status: "done", resume: RESUME_IMPORTED }));
      live(<ProfileForm />);
      document.querySelector("details")!.open = true;
      expect(screen.getByText(new RegExp(`Using ${label} · ${model} on this computer, signed in as @octocat\\.`))).toBeTruthy();
      fireEvent.change(screen.getByLabelText("Resume text"), { target: { value: RESUME_TEXT } });
      fireEvent.click(screen.getByRole("button", { name: "Extract profile" }));
      await screen.findByText("From your resume: review before saving");
      expect(startBody(fn)).toEqual({ kind: "resume", request: { resume_text: RESUME_TEXT } });
      neverLegacy(fn);
      expect((screen.getByLabelText("Education") as HTMLInputElement).value).toBe("BSc via relay");
      expect((screen.getByLabelText("Skills") as HTMLTextAreaElement).value).toBe("Go\nSQL");
      expect((screen.getByLabelText("Resume text") as HTMLTextAreaElement).value).toBe("");
      expect(JSON.stringify({ ...window.localStorage })).not.toContain(RESUME_MARKER);
      expect(JSON.stringify({ ...window.sessionStorage })).not.toContain(RESUME_MARKER);
    },
  );

  test("Profile: relay resume import shows working progress and respects the unsaved-edits replace dialog", async () => {
    let done = false;
    relayServer(() => (done ? status({ kind: "resume", status: "done", resume: RESUME_IMPORTED }) : status({ kind: "resume" })));
    live(<ProfileForm />);
    fireEvent.click(screen.getByRole("button", { name: "Start from blank" }));
    fireEvent.change(screen.getByLabelText("Education"), { target: { value: "My unsaved degree" } });
    document.querySelector("details")!.open = true;
    fireEvent.change(screen.getByLabelText("Resume text"), { target: { value: RESUME_TEXT } });
    fireEvent.click(screen.getByRole("button", { name: "Extract profile" }));
    expect(await screen.findByRole("heading", { name: "Reading your resume with your model" })).toBeTruthy();
    done = true;
    const dialog = await waitFor(
      () => {
        const d = document.querySelector("dialog[aria-labelledby=replace-title]") as HTMLDialogElement;
        expect(d.hasAttribute("open")).toBe(true);
        // showModal() opens the dialog before React renders the cleared textarea and the pending
        // import (one batch), so wait for that render too (T-043).
        expect((screen.getByLabelText("Resume text") as HTMLTextAreaElement).value).toBe("");
        return d;
      },
      { timeout: 3000 },
    );
    fireEvent.click(within(dialog).getByRole("button", { name: "Keep current" }));
    expect((screen.getByLabelText("Education") as HTMLInputElement).value).toBe("My unsaved degree");

    fireEvent.change(screen.getByLabelText("Resume text"), { target: { value: RESUME_TEXT } });
    fireEvent.click(screen.getByRole("button", { name: "Extract profile" }));
    await waitFor(() => {
      expect(dialog.hasAttribute("open")).toBe(true);
      expect((screen.getByLabelText("Resume text") as HTMLTextAreaElement).value).toBe("");
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Replace" }));
    expect((screen.getByLabelText("Education") as HTMLInputElement).value).toBe("BSc via relay");
  });

  test("Profile: uploading a DOCX with Ollama extracts text via /api/profile/extract-text then runs relay kind resume", async () => {
    const fn = routeFetch({
      "/api/profile/extract-text": () => json(200, { text: RESUME_TEXT, truncated: false, pages: null }),
      "/api/relay/runs": () => json(202, { run_id: RUN }),
      [`/api/relay/runs/${RUN}`]: (init) =>
        init.method === "DELETE"
          ? new Response(null, { status: 204 })
          : json(200, status({ kind: "resume", status: "done", resume: RESUME_IMPORTED })),
    });
    live(<ProfileForm />);
    document.querySelector("details")!.open = true;
    const input = screen.getByLabelText("Upload resume (PDF or DOCX)") as HTMLInputElement;
    const docx = new File(["PK\x03\x04"], "resume.docx", {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
    fireEvent.change(input, { target: { files: [docx] } });
    await screen.findByText("From your resume: review before saving");
    expect(calls(fn)).toContain("/api/profile/extract-text");
    expect(startBody(fn)).toEqual({ kind: "resume", request: { resume_text: RESUME_TEXT } });
    neverLegacy(fn);
    expect(input.value).toBe("");
    expect((screen.getByLabelText("Education") as HTMLTextAreaElement).value).toBe("BSc via relay");
    expect(JSON.stringify({ ...window.localStorage })).not.toContain(RESUME_MARKER);
    expect(JSON.stringify({ ...window.sessionStorage })).not.toContain(RESUME_MARKER);
  });

  test("Profile: selecting Claude calls POST /api/profile/from-resume instead of the relay", async () => {
    resetProviderForTests();
    setKey("sk-ant-abc");
    confirmClaude();
    const fn = routeFetch({
      "/api/profile/from-resume": () => json(200, RESUME_IMPORTED),
    });
    live(<ProfileForm />);
    document.querySelector("details")!.open = true;
    expect(screen.getByText(/Live mode on, signed in as @octocat/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Resume text"), { target: { value: RESUME_TEXT } });
    fireEvent.click(screen.getByRole("button", { name: "Extract profile" }));
    await screen.findByText("From your resume: review before saving");
    expect(calls(fn)).toContain("/api/profile/from-resume");
    expect(calls(fn).some((url) => url.startsWith("/api/relay"))).toBe(false);
    expect((screen.getByLabelText("Resume text") as HTMLTextAreaElement).value).toBe("");
  });
});

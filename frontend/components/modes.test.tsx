import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Assistant } from "@/components/Assistant";
import { JobAnalysisView } from "@/components/JobAnalysisView";
import { ModeBadge } from "@/components/ModeBadge";
import { PlanView, RESULT_STORAGE_KEY } from "@/components/PlanView";
import { planResult } from "@/components/planFixtures";
import { inMode, json, LIVE_NOT_SET_UP, routeFetch } from "@/components/serverFixtures";
import { SiteHeader } from "@/components/SiteHeader";
import { resetForTests, setKey, setSignIn } from "@/lib/liveSession";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }), usePathname: () => "/" }));

const LATER = new Date(Date.now() + 3_600_000).toISOString();

beforeEach(() => resetForTests());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  window.localStorage.clear();
  resetForTests();
});

describe("mode badge and note", () => {
  test("nothing while health loads, then the badge per mode", () => {
    const loading = render(inMode(<ModeBadge />, { status: "loading" }));
    expect(loading.container.textContent).toBe("");
    cleanup();
    render(inMode(<ModeBadge />, { mode: "local" }));
    expect(screen.getByText("Local mode")).toBeTruthy();
    cleanup();
    render(inMode(<ModeBadge />, { mode: "live" }));
    expect(screen.getByText("Live: no key yet")).toBeTruthy();
  });

  test("live with a key but signed out still shows Live: no key yet", () => {
    setKey("sk-ant-abc");
    render(inMode(<ModeBadge />, { mode: "live" }));
    expect(screen.getByText("Live: no key yet")).toBeTruthy();
  });

  test("live, signed in, with a key shows Live: your key", () => {
    setKey("sk-ant-abc");
    setSignIn(true, "octocat", LATER);
    render(inMode(<ModeBadge />, { mode: "live" }));
    expect(screen.getByText("Live: your key")).toBeTruthy();
  });

  test("live without model features shows Live: not set up, whatever the session holds", () => {
    setKey("sk-ant-abc");
    setSignIn(true, "octocat", LATER);
    render(inMode(<ModeBadge />, LIVE_NOT_SET_UP));
    expect(screen.getByText("Live: not set up")).toBeTruthy();
    expect(screen.queryByText("Live: your key")).toBeNull();
  });

  test("the header has five links, the fifth to /search", () => {
    render(inMode(<SiteHeader />, { mode: "live" }));
    const links = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link");
    expect(links.map((l) => l.textContent)).toEqual(["Ask", "Analyse a job", "Plan", "Profile", "Search sources"]);
    expect(links[4].getAttribute("href")).toBe("/search");
  });

  test("the live note links to /search; local has none", () => {
    render(inMode(<JobAnalysisView />, { mode: "live" }));
    expect(screen.getByText(/Live mode: sign in with GitHub, then use your own Anthropic API key or a model on your computer/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "search the sources" }).getAttribute("href")).toBe("/search");
    cleanup();
    render(inMode(<Assistant />, { mode: "local" }));
    expect(screen.queryByText(/Live mode: sign in/)).toBeNull();
    expect(screen.queryByText(/not set up for model features/)).toBeNull();
  });

  test("live without model features: the not-set-up note on every screen, form controls are disabled, links stay active, setup controls are gone", () => {
    const { container } = render(inMode(<Assistant />, LIVE_NOT_SET_UP));
    expect(container.textContent).toContain("This server is not set up for model features yet");
    expect(container.textContent).toContain("You can still edit your profile and search the sources.");
    expect(screen.getByRole("link", { name: "search the sources" }).getAttribute("href")).toBe("/search");
    const editLinkAsk = screen.getByRole("link", { name: "Edit profile" });
    expect(editLinkAsk.getAttribute("href")).toBe("/profile");
    expect(editLinkAsk.matches(":disabled")).toBe(false);
    expect(screen.getByLabelText("Your question").matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Paste a job posting" }).matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Use the sample profile (fictional)" }).matches(":disabled")).toBe(true);
    const askFieldset = container.querySelector("fieldset");
    expect(askFieldset?.disabled).toBe(true);
    expect(askFieldset?.getAttribute("aria-describedby")).toBe("mode-note");
    expect(screen.queryByRole("button", { name: "Set up live mode" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Ask" })).toBeNull();
    cleanup();
    const jobView = render(inMode(<JobAnalysisView />, LIVE_NOT_SET_UP));
    expect(screen.getByText(/not set up for model features/)).toBeTruthy();
    expect(screen.getByLabelText("Job posting").matches(":disabled")).toBe(true);
    expect(screen.queryByRole("button", { name: "Use sample posting" })).toBeNull();
    const jobFieldset = jobView.container.querySelector("fieldset");
    expect(jobFieldset?.disabled).toBe(true);
    expect(jobFieldset?.getAttribute("aria-describedby")).toBe("mode-note");
    expect(screen.queryByRole("button", { name: "Analyse posting" })).toBeNull();
    cleanup();
    window.sessionStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(planResult()));
    const planView = render(inMode(<PlanView />, LIVE_NOT_SET_UP));
    expect(screen.getByText(/not set up for model features/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Paste a job posting" }).matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Use the sample posting" }).matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Use the sample profile (fictional)" }).matches(":disabled")).toBe(true);
    const editLinkPlan = screen.getByRole("link", { name: "Edit profile" });
    expect(editLinkPlan.getAttribute("href")).toBe("/profile");
    expect(editLinkPlan.matches(":disabled")).toBe(false);
    expect(screen.getByLabelText("Correction").matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Add correction" }).matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Re-run with corrections" }).matches(":disabled")).toBe(true);
    const planFieldsets = planView.container.querySelectorAll("fieldset");
    expect(planFieldsets.length).toBe(2);
    for (const fs of planFieldsets) {
      expect(fs.disabled).toBe(true);
      expect(fs.getAttribute("aria-describedby")).toBe("mode-note");
    }
    expect(screen.queryByRole("button", { name: "Build plan" })).toBeNull();
  });

  test("the not-set-up note drops the search link when search is off", () => {
    const { container } = render(inMode(<Assistant />, { ...LIVE_NOT_SET_UP, searchEnabled: false }));
    expect(container.textContent).toContain("You can still edit your profile.");
    expect(screen.queryByRole("link", { name: "search the sources" })).toBeNull();
  });
});

describe("server gate", () => {
  test("while health loads only the checking line shows; on failure the network panel", () => {
    render(inMode(<Assistant />, { status: "loading" }));
    expect(screen.getByText("Checking the server...")).toBeTruthy();
    expect(screen.queryByLabelText("Your question")).toBeNull();
    cleanup();
    render(inMode(<Assistant />, { status: "error" }));
    expect(screen.getByText(/Can't reach the GradPath server/)).toBeTruthy();
    expect(screen.queryByLabelText("Your question")).toBeNull();
  });
});

describe("mode-rule errors in the result slot", () => {
  test("a model-route 429 is an info panel with a ticking wait; the key stays set", async () => {
    setKey("sk-ant-abc");
    setSignIn(true, "octocat", LATER);
    routeFetch({
      "/api/jobs/analyze": () =>
        json(429, { detail: "Too many requests.", code: "key_rate_limited" }, { "Retry-After": "38" }),
    });
    render(inMode(<JobAnalysisView />, { mode: "live" }));
    fireEvent.change(screen.getByLabelText("Job posting"), { target: { value: "x".repeat(60) } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse posting" }));
    expect(await screen.findByRole("heading", { level: 2, name: "Rate limit reached" })).toBeTruthy();
    expect(screen.getByText("Too many requests.")).toBeTruthy();
    expect(screen.getByText("0:38")).toBeTruthy();
    await waitFor(() => expect(screen.getByText("0:37")).toBeTruthy(), { timeout: 2500 });
    expect(screen.queryByRole("button", { name: "Set up live mode" })).toBeNull(); // the key stays set
  });

  test.each([
    ["signin_unavailable", "Sign-in is not set up on this server yet."],
    ["retrieval_unavailable", "The knowledge base is not set up on this server yet."],
  ])("a 503 %s is a neutral Not set up on this server panel with the server's text", async (code, detail) => {
    routeFetch({ "/api/jobs/analyze": () => json(503, { detail, code }) });
    render(inMode(<JobAnalysisView />, { mode: "local" }));
    fireEvent.change(screen.getByLabelText("Job posting"), { target: { value: "x".repeat(60) } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse posting" }));
    await screen.findByRole("heading", { level: 2, name: "Not set up on this server" });
    expect(screen.getByText(detail)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });
});

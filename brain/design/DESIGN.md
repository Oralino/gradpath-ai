# DESIGN.md: GradPath AI
UI design system, tokens, components, screens, and honesty contracts for GradPath AI's Next.js frontend.

- **Product context:** `../product/REQUIREMENTS.md` · **Architecture & data flow:** `../engineering/ARCHITECTURE.md`
- **Security & sanitization:** `../engineering/SECURITY.md` · **Tickets & decisions:** `../work/tickets/done/`
- **Identity:** An annotated study notebook. Warm paper surfaces, near-black ink, single teal accent for links and active states. Evidence and quotes precede interpretations.

Tokens are defined in `app/globals.css` inside `@theme { ... }`. **Dark mode is the default**: dark tokens sit on `:root`, and `:root[data-theme="light"]` overrides them with light values (no `dark:` utility prefixes required). A header toggle switches themes and persists the choice in `localStorage` (`gradpath-theme`), applied before first paint via `public/theme-init.js`.

---

## 1. Tokens

### Colors
All text/background pairings meet WCAG 2.2 AA contrast standards (minimum 4.5:1 text, 3:1 controls/borders).

| Category | Token | Light | Dark | Purpose |
|---|---|---|---|---|
| **Brand & Accent** | `--color-ink` | `#1C1B19` | `#ECE8E1` | Body text, headings, primary button fill |
| | `--color-link` | `#0F5C66` | `#6FC3CB` | Links (underlined), active accents |
| | `--color-focus` | `#0F5C66` | `#6FC3CB` | Focus ring outline only (3px offset) |
| **Surface** | `--color-paper` | `#FAF8F4` | `#161513` | Page background |
| | `--color-surface` | `#FFFFFF` | `#1F1E1B` | Cards, forms, panels, dialog |
| | `--color-sunken` | `#F2EFE9` | `#121110` | Posting quotes, tray containers, code |
| **Text** | `--color-ink` | `#1C1B19` | `#ECE8E1` | Primary text |
| | `--color-ink-muted` | `#5C5A55` | `#A8A39A` | Captions, meta lines, section labels, counters |
| **Borders** | `--color-line` | `#8A857B` | `#77726A` | Meaning-bearing borders (inputs, buttons, checks) |
| | `--color-rule` | `#E2DDD3` | `#2E2C28` | Dividers, card outlines, roadmap rail |

### Semantic Tones
Color is never the sole indicator; each tone is paired with a distinct icon and explicit wording.

| Tone | Text / Accent (Light / Dark) | Tinted BG (Light / Dark) | Status Meaning |
|---|---|---|---|
| **Positive** | `#1E5631` / `#8FD19E` | `#E6F2E9` / `#1B2E21` | Evidenced, covered, demonstrated, checked |
| **Caution** | `#6B4A00` / `#E8C36A` | `#FBF1D9` / `#33280F` | Weak evidence, partial, open issues, low confidence |
| **Gap** | `#7A3410` / `#F0A77E` | `#F7EAE1` / `#3A2116` | Not covered by knowledge base, not yet evidenced |
| **Stopped** | `#8C1D18` / `#F4A3A0` | `#FBE9E7` / `#3D1A19` | Fallback, blocking issues, validation errors |
| **Neutral** | `#5C5A55` / `#A8A39A` | `#EFECE6` / `#2A2925` | Eligibility (not assessed), minor notes, preferred |
| **Info** | `#0F5C66` / `#6FC3CB` | `#E4F0F1` / `#142C2F` | Informational notes, needs input, live mode strip |

### Typography
Single font family: **Atkinson Hyperlegible Next** (`--font-atkinson`, via `next/font/google`). Numbers that update dynamically use `tabular-nums`. Reading measures cap at `max-w-reading` (40rem / ~68ch).

| Token | Size | Weight | Line Height | Usage |
|---|---|---|---|---|
| `--text-display` | 28px (1.75rem) | 600 | 1.2 | Page `h1` (single instance per page) |
| `--text-title` | 22px (1.375rem) | 600 | 1.3 | Section `h2` (result titles, plan sections) |
| `--text-heading` | 18px (1.125rem) | 600 | 1.4 | Card/Step `h3` (roadmap topics, questions) |
| `--text-body` | 16px (1rem) | 400 | 1.6 | Answers, reasoning, input fields (prevents iOS zoom) |
| `--text-label` | 14px (0.875rem) | 600 | 1.4 | Field labels, buttons, badges |
| `--text-small` | 14px (0.875rem) | 400 | 1.5 | Citation lists, help text, quotes |
| `--text-meta` | 13px (0.8125rem) | 400 | 1.4 | Route lines, hostnames, timestamps, counters |

### Spacing, Radius & Elevation
- **Spacing:** Tailwind default rem scale; primarily `1` (4px), `2` (8px), `3` (12px), `4` (16px), `6` (24px), `8` (32px), `12` (48px).
- **Radius:** `--radius-sm` (3px: badges, chips), `--radius-md` (6px: buttons, inputs, cards, dialog), `--radius-full` (progress dots).
- **Elevation:** Flat aesthetic without decorative drop shadows.
  - Level 0: `bg-paper` (page base).
  - Level 1: `bg-surface border border-rule rounded-md` (cards, forms, panels).
  - Level 2: `bg-paper border-b border-rule` (sticky header).
  - Dialog: Native `<dialog>`, `bg-surface border border-line shadow-[0_8px_24px_rgb(0_0_0/0.12)] backdrop:bg-black/60`.
- **Layout:** Shell is `max-w-5xl mx-auto px-4 sm:px-6 lg:px-8`. Minimum supported viewport: 375px. Touch targets are `h-11 sm:h-10` (>= 44px on mobile).

---

## 2. Core Components & Patterns

- **Buttons:**
  - *Primary:* `bg-ink text-paper rounded-md px-4 text-label hover:bg-ink/90 disabled:opacity-50 h-11 sm:h-10`.
  - *Secondary:* `bg-surface text-ink border border-line rounded-md px-4 text-label hover:bg-sunken h-11 sm:h-10`.
  - *Text Button:* `text-link underline underline-offset-4 text-label hover:opacity-80`.
  - *Destructive:* Secondary styling with `text-stopped border-stopped hover:bg-stopped/10`.
- **Form Controls:** Labels sit above inputs; help and error messages sit below. Inputs use `bg-surface border border-line rounded-md px-3 py-2 text-body`. Invalid states use `aria-invalid="true"`, border `border-stopped`, and an inline error with an octagon icon linked via `aria-describedby`. Length-limited inputs display counters (`text-meta tabular-nums`).
- **Status Badges:** `inline-flex items-center gap-1 rounded-sm border px-2 py-0.5 text-label`.
  - Check (Positive): `complete`, `answered`, `demonstrated`, `covered`.
  - Half-Circle (Caution): `partial`, `partially_evidenced`, `weak_evidence`.
  - Hollow Circle (Gap): `insufficient_evidence`, `not_yet_evidenced`, `not_covered`.
  - Dash (Neutral): `not_applicable`, eligibility.
  - Triangle (Caution): `complete_with_limitations`, unverified quotes.
  - Octagon (Stopped): `fallback`, blocking issues, system errors.
- **Posting Quotes:** `border-l-2 border-line bg-sunken pl-3 py-2 text-small`. Exact user/posting text displayed before interpretation.
- **Citations:** Ordered lists `<ol className="space-y-3">`. Title links to source URL (`target="_blank" rel="noopener noreferrer"` with "(opens in new tab)"), accompanied by section name and hostname in `text-meta text-ink-muted`. Compact roadmap citation chips use `rounded-sm border border-rule bg-sunken px-2 py-0.5 text-small`.
- **Route Line:** Under assistant responses: `text-meta text-ink-muted` (e.g. `"Knowledge-base answer · chosen by rules"`). Details disclosure reveals scores and classification reasoning.

---

## 3. Honesty States & Stage Tracking

Headings, banners, and announcements adapt dynamically to honest result status:

```
+-- Status Banner (Tone-specific border & background) ----------------+
| [Icon] Headline                                                    |
| Body explanation of limitations or unfinished stages               |
| Actionable next steps / What you can do                            |
+--------------------------------------------------------------------+
```

- **`complete`:** Heading "Preparation plan", positive "Checked" badge, meta line confirming no blocking issues. Minor issues in `<details>`.
- **`complete_with_limitations`:** Caution banner "Finished with open issues". Lists blocking issues prominently.
- **`partial`:** Caution banner "Partial plan: not fully checked". Unfinished sections display "Not produced in this run".
- **`fallback`:** Stopped banner "Stopped early: partial result". Lists finished vs not finished stages, followed by available fallback guidance.
- **`insufficient_evidence`:** Gap panel "Not covered by the knowledge base". Explains absence of evidence without hallucinating.

**Stage Labels:**
`analyze_job` ("Read the job posting") · `analyze_profile` ("Read your profile") · `retrieve_knowledge` ("Search the knowledge base") · `analyze_gaps` ("Compare requirements with your profile") · `plan_roadmap` ("Plan the roadmap") · `interview_questions` ("Write interview questions") · `evaluate` ("Check the plan") · `revise` ("Revise the plan") · `finalize` ("Assemble the result").

---

## 4. Screens & Workflows

### Navigation & Header
Global header includes:
1. Brand wordmark: `"GradPath"` (`text-label`, non-interactive link to home).
2. Navigation links: `"Ask"` (`/`), `"Analyse a job"` (`/job`), `"Plan"` (`/plan`), `"Profile"` (`/profile`), `"Search sources"` (`/search`). Current page marked with `aria-current="page"`.
3. Mode indicator badge: Local mode, Live mode (key / monitor glyph), or `"Live: not set up"` (neutral, info glyph) when the server has no model features.
4. Theme toggle button: Moon/Sun icon with `"Dark mode"`.

### Screen 1: Assistant (`/`)
- Headline: `h1` "Ask GradPath".
- Composer: Multi-line query textarea, character counter, attachment tray for Job Posting and Profile.
- Empty State: Three clickable example prompt buttons.
- Result: Directly renders Answer Card, Preparation Plan, or explanatory error/state panel.

### Screen 2: Job Analysis (`/job`)
- Headline: `h1` "Analyse a job posting".
- Input: Textarea (up to 20,000 chars) with "Use sample posting" button.
- Output: Requirements grouped by importance (`Required`, `Preferred`, `Eligibility`). Each item shows posting quote, coverage badge, study notes, and citation chips. "Build a preparation plan from this posting" deep-links to `/plan`.

### Screen 3: Preparation Plan (`/plan`)
- Headline: `h1` "Preparation plan".
- **Inputs Tray (`bg-sunken p-3 rounded-md`):**
  - **Job posting row:** If set, displays `"Job posting: pasted, {n} chars"` with `"Edit"` and `"Remove"`. If open, textarea (8 rows, 50–20,000 chars) with `"Done"`. If missing, displays `"Job posting: missing"` with `"Paste a job posting"` and `"Use the sample posting"`.
  - **Profile row:** If set, displays `"Profile: {Saved profile | Sample new grad}"` with `"Remove"`. If missing, displays `"Profile: missing"` with `"Use your saved profile"` and `"Use the sample profile (fictional)"`. Includes link `"Edit profile"` -> `/profile`.
  - **Action Row:** Displays `"Build plan"` (or `"Build plan again"` when a plan result is currently shown). Model size recommendation note shown if unverified.
- **Plan Result Layout:**
  - Sticky left-column in-page navigation (on `lg` viewports): Skills gap, Roadmap, Interview questions, What still helps.
  - Skills gap overview grouped by status.
  - Roadmap items arranged along an ink rail (`border-l border-rule pl-6`), showing effort estimates (`~{n} h (estimate)`), objectives, exercises, and citation chips.
  - Interview questions with model answer criteria.
  - Corrections loop: Textarea for user feedback (up to 10 corrections) with `"Re-run with corrections"`.

### Screen 4: Profile (`/profile`)
- Stored entirely client-side in browser `localStorage`.
- "Fill from a resume" disclosure: Upload a PDF/DOCX resume (primary, up to 2 MB) or paste resume text (fallback) for structured profile extraction using the active provider (Claude, Ollama, or llama.cpp via browser relay). Replaces empty fields or confirms before overwriting.
- Structured profile editor: Education (multi-line textarea, up to 500 chars, one degree/program per line), Skills, Coursework, Projects, Experience, Study availability. Sample profile loader and destructive "Clear profile" dialog.
- Collapsible sections (T-033): each section is a native `<details>` whose `<summary>` (`text-label`, top `border-rule` divider) is its title; "Expand all" / "Collapse all" text buttons sit above them. Sections start open. Project and Experience rows are nested `<details>` cards (`border-rule bg-sunken p-3`) whose summary reads `"Project 2 · {name}"` / `"Experience 1 · {role}, {organisation}"` (detail in `text-ink-muted`); a loaded, sample or imported profile's rows start collapsed, a new row starts open. Row titles never use a fieldset `<legend>` (it draws on the box's border). A failed save or an error-summary link opens the section and row that hold the field.

### Screen 5: Search Sources (`/search`)
- Query input with 2 searches/minute rate-limit indicators.
- Direct passage retrieval without model generation. Citations accompanied by verbatim excerpts.

---

## 5. Live Mode, Provider Picker & Server Wake Screen

### Live Mode & GitHub Sign-In (T-026)
Live mode requires user authentication via GitHub OAuth (replaces legacy shared passcode) plus an LLM provider:

```
+-- Live Sign-In & Key Controls -------------------------------------+
| Signed in as @login  [ Sign out ]                                  |
| (or: [ Sign in with GitHub ] - Account must be >= 30 days old)     |
| We keep only your GitHub username and id in a 1-day cookie.        |
|                                                                    |
| API Key: [ sk-ant-...................... ] [ Show / Hide ]         |
| Sent per request to Anthropic. Stored in tab memory only.          |
+--------------------------------------------------------------------+
```

- **Not set up (T-034, T-035):** If the server reports no model features (`models_enabled` false: sign-in or knowledge base missing), the mode note reads "This server is not set up for model features yet, so Ask, job analysis, plans and resume import are unavailable. You can still edit your profile and search the sources." Forms stay visible with interactive contents wrapped in `<fieldset disabled>` (disabling inputs and buttons while keeping `Edit profile` links usable; disabled controls use muted styling without dimming the fieldset or links); the setup row, picker and submit row are hidden, and resume import shows a one-line note. A 503 `signin_unavailable` or `retrieval_unavailable` from a model route shows a neutral panel headed `"Not set up on this server"` with the server's text. An unknown `app_mode` is treated as live.
- **Key Security:** Anthropic API key resides exclusively in React tab state; it is never written to `localStorage`, `sessionStorage`, cookies, URLs, or backend storage.

### Model Provider Picker Modal (T-029)
Triggered via `"Set up live mode"` or `"Change"` in form submit areas. Rendered inside a native `<dialog>` with focus trap and backdrop:

```
+-- Provider Picker Dialog (showModal) -----------------------------+
| Use live mode                                                 [x]  |
| Signed in as @login  [ Sign out ]                                  |
|                                                                    |
| (o) Claude (your API key)                                          |
| (*) Ollama on this computer (http://localhost:11434)   [ Connect ] |
| (o) llama.cpp on this computer (http://localhost:9931/v1)          |
| (-) Model in your browser [Coming soon]                            |
|                                                                    |
| [check] Connected: 4 models found                                  |
| Model: [ llama3.1:8b (8B)  v ]                                     |
| Note: Plan requires 7B or larger for reliable structured output.   |
|                                                                    |
| [ Use this model ]   [ Cancel ]                                    |
+--------------------------------------------------------------------+
```

- **Local Server Addressing:** Validates origins against `localhost` or `127.0.0.1` (CSP3 rejects bracketed IPv6 literals; `localhost` resolves to IPv6 automatically).
- **Collapsed Strip (`ProviderStrip`):** Displays active provider and authenticated GitHub handle with `"Change"` and `"Sign out"` controls.

### Server Waking Screen (T-028)
Full-page cover (`fixed inset-0 z-50 bg-paper`) displayed when Render's free tier spins up from sleep (>2 s initial health check delay):

```
+--------------------------------------------------------------------+
| GradPath                                           (wordmark only) |
|                                                                    |
|                   o---o                                            |
|                  /  \ |\    o      <- 7-node SVG nerve cell        |
|                 o    (o)--o           sequential teal firing loop  |
|                  \   /   \|                                        |
|                   o-----o                                          |
|                                                                    |
|              Waking up AI braincells...                            |
|                        0:24                                        |
+--------------------------------------------------------------------+
```

- **Animation:** 7 ink SVG nodes; each node lights sequentially with teal accent (`motion-safe:animate-fire`, 2.8s loop). Reduced-motion shows a still drawing with the central node highlighted.
- **Timeout & Failure:** If the backend does not answer within 3 minutes, the drawing halts, the timer stops, and the screen displays `"The braincells didn't wake up."` with a `"Try again"` button and a link to public GitHub issues.

---

## 6. Accessibility & Security Invariants

### Accessibility (WCAG 2.2 AA)
- Semantic landmarks (`header`, `main`, `footer`, `<nav aria-label="...">`). Single `h1` per page; no skipped heading levels.
- Skip to content link placed before header.
- Visible focus rings (`focus-visible:outline-2 outline-offset-2 outline-focus`) maintained on all interactive elements.
- Live announcements via polite `sr-only` region for status transitions; timers avoid noisy continuous announcements.
- Dialogs utilize native `<dialog>` with standard modal accessibility and keyboard dismiss (`Escape`).

### Security Invariants
- **XSS & Content Sanitization:** Untrusted model outputs and user uploads are rendered as React text children or parsed through `components/ModelText.tsx` into a strict whitelist of safe React elements. `dangerouslySetInnerHTML` is prohibited.
- **Link Protocol Validation:** External citation links strictly require valid `http:` or `https:` protocols; malformed URLs render as plain text.
- **Ephemeral Secrets:** API keys and sensitive tokens are kept strictly in tab memory; no persistence to Web Storage or cookies.
- **Privacy Policy:** External network requests to local servers (`localhost`) require explicit user initiation via `"Connect"`.

---

## 7. Do's and Don'ts

| Do | Don't |
|---|---|
| Place quotes and evidence before model interpretations | Use purple/blue AI gradient glow effects, sparkles, or robot icons |
| Alter result heading levels and text on partial results | Use deceptive progress bars or simulated percentage counters |
| Label all estimates clearly (`~{n} h (estimate)`) | Rely on color alone to communicate status |
| Preserve form inputs across error states and retries | Use tooltips to conceal required information |
| Keep empty states concise with actionable sample buttons | Introduce cheerleading marketing slogans or motivational filler |

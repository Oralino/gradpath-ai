# T-033: profile row titles and collapsible sections
- **Type:** bug + change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
On `/profile`, the "Project 1" / "Experience 1" row titles sat on the row box's top border and
spilled into it (owner screenshot, 2026-12-01). The owner also asked for every profile section to be
collapsible so a long profile is easier to move around.

## Cause
`ProfileForm.tsx:Row` used a `<legend>` as the visible title of a bordered `<fieldset>`. Browsers
draw a legend centred on the fieldset's top border, so with `bg-sunken` and `px-1` the text straddled
the border instead of sitting inside the box.

## Decision
- Every profile section (Education, Skills, Coursework, Projects, Experience, Study availability)
  and every Project / Experience row is a native `<details>`; its `<summary>` is the visible title,
  so the title sits inside the box. The row's `<fieldset>` stays for grouping, named with
  `aria-labelledby` pointing at the summary's "Project 2" span (no visible legend).
- Open state lives in `ProfileForm` (a set of collapsed ids), not in the DOM, so a failed save and
  the error-summary links can open the section and row that hold a field before focusing it.
- Sections start open (the form reads as before); rows of a loaded, sample or imported profile
  start collapsed and show the project name or role, so a long profile is quick to scan. A new row
  starts open. "Expand all" / "Collapse all" text buttons sit above the sections.
- Fields whose section title repeats their label (Education, Skills, Coursework) keep the label for
  screen readers only.
- Rejected: a custom accordion with `aria-expanded` buttons and `hidden` panels (more code for the
  same behaviour); keeping the `<legend>` and nudging it with CSS (browsers draw legends on the
  border by design, and `float` hacks behave differently across browsers).

## Changes
- Branch: `fix/t-033-profile-sections`
- PR: [#23](https://github.com/Oralino/gradpath-ai/pull/23)
- Files touched: `frontend/components/ProfileForm.tsx`, `ProfileForm.test.tsx`,
  `brain/design/DESIGN.md`
- Commits (hash, message):
  - `6531bc7` fix: put profile row titles inside their boxes and make profile sections collapsible (T-033)

## Verification
- `ProfileForm.test.tsx`: 4 new tests (sections open / rows collapsed with names, Expand / Collapse
  all, a failed save opens the row with the error, an error link opens a collapsed section and
  focuses the field); all 16 pass.
- Browser (local dev, saved sample profile): row titles sit inside their boxes, rows collapse and
  expand, no console errors.

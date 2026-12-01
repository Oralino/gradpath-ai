// Test helpers for the HTML-injection regression tests (T-040). Used by ProfileForm.test.tsx and
// ResumeImport.test.tsx. Each payload would set window.__xss if it ever ran; React must show them
// as plain text, so the page must hold no element or event attribute they try to create.
import { expect } from "vitest";

export const PAYLOADS = [
  '<img src=x onerror="window.__xss=1">',
  "<script>window.__xss=2</script>",
  '"><svg onload="window.__xss=3">',
  '</textarea><img src=x onerror="window.__xss=4">',
  '<iframe srcdoc="<script>parent.__xss=5</script>"></iframe>',
];

/** Every payload joined, one per line: fits the 1,200-character description fields. */
export const ALL_PAYLOADS = PAYLOADS.join("\n");

/** Fails if any payload became real markup or ran. Call after rendering untrusted text. */
export function expectNoInjection(root: ParentNode = document) {
  expect((window as unknown as { __xss?: unknown }).__xss).toBeUndefined();
  expect(root.querySelectorAll('img[src="x"], svg[onload], iframe, script').length).toBe(0);
  const withHandlers = [...root.querySelectorAll("*")].filter((el) =>
    [...el.attributes].some((a) => a.name.toLowerCase().startsWith("on")),
  );
  expect(withHandlers.map((el) => el.outerHTML.slice(0, 80))).toEqual([]);
}

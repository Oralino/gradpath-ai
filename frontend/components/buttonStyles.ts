// Button class strings from DESIGN.md (Components). Shared so every form uses the same three
// looks. Heights follow the theme toggle: 44px touch target on mobile, 36px from sm.
export const primaryButton =
  "inline-flex h-11 items-center justify-center rounded-md bg-ink px-4 text-label text-paper transition-colors duration-150 hover:bg-ink/90 disabled:opacity-50 disabled:cursor-not-allowed sm:h-9";
export const secondaryButton =
  "inline-flex h-11 items-center justify-center rounded-md border border-line bg-surface px-4 text-label text-ink transition-colors duration-150 hover:bg-sunken disabled:opacity-50 disabled:cursor-not-allowed sm:h-9";
export const textButton =
  "text-link underline underline-offset-4 disabled:text-ink-muted disabled:no-underline disabled:cursor-not-allowed";

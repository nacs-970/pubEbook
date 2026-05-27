---
status: partial
phase: 02-reading-loop
source: [02-VERIFICATION.md]
started: 2026-05-28T00:00:00Z
updated: 2026-05-28T00:00:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. Auto-hide chrome bar
expected: Chrome bar fades to opacity 0.15 after 2 seconds of no scroll or mouse activity; returns to full opacity on any scroll, mouse movement over bar, or focus within bar
result: [pending]

### 2. TOC panel slide-in
expected: TOC button opens slide-in panel from right showing chapter entries; clicking a chapter jumps to it and closes panel; settings panel closes if open; TOC button hidden when no TOC entries
result: [pending]

### 3. Reader settings immediate CSS apply
expected: Toggling any of the 5 preference buttons (Theme, Font, Size, Width, Spacing) applies CSS change immediately without page reload; value persists after page reload (automated-tested DB persistence, visual CSS apply is browser-only)
result: [pending]

### 4. Progress save on tab close + resume
expected: Closing tab while reading saves progress via sendBeacon; reopening book resumes at saved anchor position
result: [pending]

### 5. Live SE HTML chrome strip
expected: Opening a real book fetches SE HTML, strips SE nav/header/footer, renders only book content within reader shell (no SE branding visible in reader)
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps

# Polish narrow Web Runner layout

## Goal

Keep the ClipFerry-style Web Runner readable on narrow phone-sized viewports by
making path fields full-width and keeping picker actions easy to tap.

## Requirements

* Preserve all existing IDs, browser scripts, and desktop layout behavior.
* At widths up to 560px, stack each path input above its picker controls.
* Keep file and directory controls side by side when space permits.
* Make output picker controls full-width when the output row collapses.
* Keep action buttons comfortable to tap and preserve visible focus states.
* Add deterministic CSS contract assertions.

## Acceptance Criteria

* [x] A narrow-screen media rule exists and targets the path rows and actions.
* [x] Existing Web Runner behavior IDs remain unchanged.
* [x] Compile, CLI help, render contract, and `git diff --check` pass.
* [x] Commit `88c3614` reached `main` and CI run `52956347109` passed all
  304 tests. Local verification passed all 26 Web Runner tests and the
  full 304-test suite.
* [x] Chromium confirmed the layout at 12 widths from 320px to 1280px
  with long paths and no horizontal page overflow. At 560px both fields
  filled their rows. At 561px each field shared a row with its pickers.

## Definition of Done

* The mobile layout is documented in the code spec.
* No new dependency, asset, API route, or runtime behavior is introduced.

## Out of Scope

* Desktop spacing changes.
* Changes to file picking, path resolution, or audit subprocess commands.

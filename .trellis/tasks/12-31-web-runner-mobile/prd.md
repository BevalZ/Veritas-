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
* [ ] A focused commit is pushed and CI passes.

## Definition of Done

* The mobile layout is documented in the code spec.
* No new dependency, asset, API route, or runtime behavior is introduced.

## Out of Scope

* Desktop spacing changes.
* Changes to file picking, path resolution, or audit subprocess commands.

# Align Web Runner UI with ClipFerry visual language

## Goal

Give the local Web Runner a calm, card-first visual shell inspired by the
ClipFerry product language while preserving every audit action, local-only
boundary, and existing browser behavior. The first step is a CSS and markup
polish that is easy to review and roll back.

## What I already know

* `veritas/web_runner.py` owns the static CSS, body markup, and browser scripts.
* Existing tests assert the rendered shell and key behavior by string contract.
* The current shell already has cards, a three-step workflow strip, drag and
  drop input, live logs, report output, and recent runs.
* The local runner must not expose secrets or add provider calls.
* Research distinguishes two public ClipFerry products. The recommended
  reference is the clipboard card product because its glass cards and local
  privacy map to this workbench.

## Assumptions (temporary)

* The first implementation targets the clipboard-product language because its
  cards, folders, and local privacy status map to the existing workbench.
* The first step is limited to the Web Runner shell. Desktop Tk layout and
  report rendering remain unchanged until the visual direction is confirmed.
* No external fonts, images, JavaScript packages, or network assets are added.

## Research References

* [`research/clipferry-language.md`](research/clipferry-language.md) — two
  same-name products were compared and the clipboard card language was
  recommended.

## Open Questions

* The clipboard card product is the working reference for this step. If the
  user later selects the transfer product, the shell skin will be revisited as
  a separate decision.

## Requirements (evolving)

* Preserve all existing Web Runner IDs, API calls, status classes, and scripts.
* Introduce a small reusable visual token set for background, cards, borders,
  accent, muted text, and success or failure states.
* Make the input, current run, report, config, log, and recent-run areas read as
  distinct cards with consistent spacing and focus states.
* Keep the design readable on narrow screens and usable with keyboard focus.
* Add deterministic tests for the new visual shell markers and responsive rules.

## Acceptance Criteria (evolving)

* [x] The clipboard-card ClipFerry reference is recorded in this PRD as the
  working assumption.
* [x] Web Runner markup keeps existing behavior IDs and gains stable visual
  hooks for the card shell.
* [x] CSS uses local tokens, consistent card treatment, visible focus states,
  and a narrow-screen layout without external assets.
* [x] New assertions cover the visual contract. The local environment lacks
  pytest, so the full unit suite remains delegated to CI.
* [x] Local compile, CLI help, and `git diff --check` pass.
* [x] Focused commit `a668900` is pushed to `main` and CI run
  `52954736669` passes.

## Definition of Done

* Tests cover changed behavior and visual contract markers.
* The project CI gate is green.
* The implementation and visual decision are documented.
* No provider call, release, or generated report is introduced.

## Out of Scope

* Audit logic, provider adapters, report data contracts, and API routes.
* Rebuilding the desktop Tk GUI in this step.
* Adding a front-end framework, bundler, analytics, or remote assets.
* A full product-wide redesign across every report artifact.

## Technical Notes

* Primary file is `veritas/web_runner.py`.
* Compatibility exports in `paper_audit.py` must continue to point at the same
  helpers.
* Relevant tests are in `tests/test_core.py`, especially the Web Runner shell
  and route behavior cases near the end of the file.
* The previous baseline commit `e2d185a` is pushed to `origin/main`.

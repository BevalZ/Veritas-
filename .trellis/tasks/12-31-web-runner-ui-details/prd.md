# Refine the local Web Runner using ClipFerry UI patterns

## Goal

Make the local paper workbench easier to scan and operate. Use the restrained
surfaces, compact rows, clear state labels and keyboard cues of 拾贴 ClipFerry.
Keep Veritas branding and existing audit semantics.

## Scope

* Separate report outcomes visually, including limited coverage.
* Make the idle, running, failure and history views useful at phone and
  desktop widths. Keep paths, summaries, logs and artifacts readable.
* Align surfaces, controls and spacing with ClipFerry's local desktop UI.
* Keep existing IDs, actions, API routes, payloads, local operation and
  artifact semantics. Add no dependencies, external assets or release steps.

## Acceptance

* [ ] Distinct, readable report states with text labels.
* [ ] Layout and interaction checks on narrow and wide screens.
* [ ] Rendered-page contracts and deterministic tests pass.
* [ ] Each focused change is pushed separately to main with successful CI.

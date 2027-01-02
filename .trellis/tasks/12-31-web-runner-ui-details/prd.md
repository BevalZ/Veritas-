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

## Keyboard access to run logs

Include populated logs in the keyboard tab order with the same visible focus outline as the other controls. Skip the empty placeholder before a run, on restart and after a launch failure. Verify keyboard scrolling, preserved reading position during polling, forced colors and narrow screens. Keep route and log cursor behavior unchanged. Remote publication is outside this session.

The focus and markup checks reproduced the gap on a6b7168. After the change, Chromium passed Tab, PageUp, append, End and reset at 320, 560, 901 and 1366 px in both default and forced colors. CPython 3.11 and 3.14 each passed 365 tests, compilation, CLI help and both replays. Rendered JavaScript syntax passed with no added Ruff findings. This step was verified locally.

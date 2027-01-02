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

## New lines while reading older logs

On 37f3f95, Chromium at 320 and 1366 px preserved the selected text and scroll position across two batches and an empty poll. Readers had no indication that three more lines had arrived.

* Show the accumulated number of received lines and a native “回到最新” button below the log only when new lines arrive while scrolled up. Preserve the selection, reading position and focus. Keep the absolute cursor and missing-line notice independent of the count.
* Clear the count and resume following on scroll to the bottom, End or button activation. Support Tab, Enter, Space and pointer input. Keep the final batch available after completion and reset on a new run or failed launch.
* Check narrow and wide screens, forced colors, and the deterministic suite locally. Keep the existing polling API and add no dependencies or release steps.

Chromium passed all 32 combinations of 16 widths (320–1440 px) and two color modes. Additional checks covered mouse selection during an append, touch input and delayed responses after a run switch. Over local HTTP, 2,050 lines produced a separate 50-line gap notice and 2,000 pending lines. The final two lines raised the count to 2,002. CPython 3.11 and 3.14 each passed 367 tests, compilation, CLI help and both replays. Rendered JavaScript syntax passed with no new Ruff findings.

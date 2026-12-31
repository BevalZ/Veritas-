# Keep Web Runner keyboard focus visible in forced colors

## Goal

Show which control has keyboard focus even when the browser suppresses shadows.
At 320px and 1280px in Chromium's forced-colors mode, 12 of 13 controls lost
both their outline and their shadow during Tab navigation.

## Scope

* Follow the 2px outline and 2px offset used by 拾贴 ClipFerry. Keep the
  Web Runner accent token and allow the browser to apply system colors.
* Cover path fields, the fresh-run checkbox, buttons and artifact links.
* Preserve control dimensions, tab order, scripts, API calls and dependencies.

## Acceptance criteria

* [x] The rendered stylesheet test failed on the old focus rule and passed
  with the new outline.
* [x] Chromium verified the computed outline and painted pixels after Tab
  navigation for 13 controls at 320px and 1280px, with forced colors and
  reduced motion each on and off. All 104 checks passed.
* [x] Local checks passed for 26 Web Runner tests, the full 304-test suite,
  12 viewport widths, compilation, CLI help and whitespace.
* [x] Commit `a0d53b8` reached `main`. CI run `52958478931` passed compilation,
  all 304 tests and the CLI help check.

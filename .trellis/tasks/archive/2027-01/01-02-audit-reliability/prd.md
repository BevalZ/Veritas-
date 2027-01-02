# Veritas workflow reliability and peer review

## Goal
Review the complete path from selecting a paper to acting on reports. Compare
relevant public repositories, verify failure modes offline, and implement a
focused improvement to reliability shared by the browser and desktop.

## Requirements
Preserve CLI compatibility, real provider boundaries, manual review, and the
distinction between complete, limited and failed outcomes. Reproduce failures
on v0.1.0 before changing code. Keep the published release intact.

## Acceptance
- [x] Record the coverage, evidence, sources and priorities for follow-up.
- [x] Demonstrate recovery of log updates past 2,000 lines without duplicates.
- [x] Verify reliable final state and actionable outputs using deterministic tests.
- [x] Check compilation, full suite, CLI help, and browser interaction.

## Reproduced on ee65821
Repeated checks reused provider errors, a changed source reused cached
extraction, a DOI landing page with only an error title produced a match,
offset 2000 did not advance, an old complete report won over a new failure,
and a history write error left a phantom active run.

## Scope for reliable reruns
- [x] Invalidate outdated extraction and unusable lookup results and keep the
  text cache-only path free of text model calls.
- [x] Preserve trustworthy evidence, log continuity and report identity after
  provider failures, restarts and reused output directories.
- [x] Document residual risks and verification steps. No remote publication.

## Verification
The full suite passed 323 tests. Two synthetic replays, compilation,
CLI help, JavaScript syntax, and 210 Chromium log checks passed. The HTTP
probe exercised 4,501 lines, an invalid offset, and a terminal poll race
with a controlled browser response. No live provider calls were required.
See docs/reviews/reliability-2027-01-02.md for the findings and remaining work.

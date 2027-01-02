# Preserve follow-up drafts within a single audit

## Goal

Keep every changed, saved draft recoverable when a reviewer generates the same kind and language again. Web and desktop must load the latest successful draft.

## Acceptance criteria

- Recover the exact bytes of a manually edited draft after repeated generations.
- Read the latest version through both the report service and the desktop flow.
- Keep the original on backup failure and surface the failure.
- Add regression tests and run the full suite.

## Baseline

Local commit 582ca15 already saves changed drafts to history. Verify the existing flow and close gaps in its recovery guarantees. Unsaved external editor buffers, migration of previously overwritten files, publishing and remote services are out of scope.

## Implementation and verification

- Preserve the stable Markdown names, history layout, optional previous_draft_path and per-run identity. Do not produce an archive for identical content.
- Serialize saves per follow-up directory across the local service and desktop. Protect the log from truncation and failed metadata publication, and keep a saved manual edit live when the save fails.
- Refresh saved drafts from disk in the HTML panel and the native desktop preview. Preserve manual confirmation and failed-report restrictions.
- Preserve edits made directly in the report textarea on regeneration of the same kind and language. Keep those edits separate from the model context and retain the text on failure.
- Verify with synthetic text, temporary directories, injected failures, concurrent writers, localhost HTTP, desktop actions, compilation, CLI help and synthetic replays. Keep shared cache behavior unchanged.

See [baseline observations](research/retention.md).

## Results

- The baseline passed 331 tests. The final suite passed 345 tests on both CPython 3.11.18 and 3.14.10, including 14 new cases. Both synthetic replays, compilation, CLI help, rendered JavaScript syntax and diff checks passed. Ruff reported no added issues on the changed Python files.
- Exercised a generated HTML report in Chromium and the native Tk desktop window under Linux Xvfb, with synthetic draft text. Both the Web Runner and the standalone localhost action service passed. Covered direct browser edits, disk edits, fresh reads, four kind/language combinations, failure messages, previous-version paths and retry. The minimum desktop width and five browser widths were checked.
- Six processes with four threads each performed 96 saves and reads per Python version. The 97 records matched the initial manual edit, intervening drafts and live file. Fault injection also verified recovery copies when restoring metadata failed.
- Windows and live model services were outside the local verification environment. The file lock coordinates cooperating processes. External editors can still write between the final comparison and replacement.

## Continuation after d2a6649

- Recover automatically when a process exits between changing article identity, generation log and draft. Reloading and retrying must retain only completed versions and never replace the reviewer's later manual changes.
- Detect damaged metadata before calling the model and check it again when saving. Keep the same scope, API, backup layout and manual-review requirements.
- Exercise first saves, repeated saves, interruption after each file replacement and interrupted rollback. Verify recovery through the HTTP and desktop paths and rerun the full suite.

Recovery verification passed 354 tests on CPython 3.11 and 3.14, including nine new interruption and metadata cases. Both synthetic replays, compilation, CLI help, JS syntax and diff checks passed with no additional Ruff findings. Recovery targets process exit on a local filesystem. It does not promise durability after hardware failure.

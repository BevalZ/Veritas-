# Quality Guidelines

> Code quality standards for backend development.

---

## Overview

The project relies on lightweight command-line verification plus deterministic
fake/replay fixtures because critical production capabilities call third-party
services. Default tests must not require API keys or network access.

---

## Forbidden Patterns

- Default tests must not call Crossref, OpenAlex, PubMed, MinerU, text LLMs,
  image semantic LLMs, or imagedetector.
- Do not promote new record-mode evaluation output into replay fixtures without
  reviewing the adapter, model, prompt version, schema version, risk rule
  version, input hash, and response payload.
- Do not render malformed LLM findings into complete reports.

---

## Required Patterns

- Use fake adapters or replay fixtures for deterministic tests.
- Evaluation records must include adapter, model, prompt version, schema
  version, risk rule version, input hash, timestamp, and response.
- Prompt, schema, adapter, and risk-rule version constants live in
  `veritas/versions.py`; do not redefine them in compatibility modules.
- Prompt, schema, or risk-rule changes must run the synthetic replay suite or
  document why evaluation was not run.
- Default synthetic replay must include both a clean low-risk case and at least
  one high-risk red-flag case so rule demotion/promotion regressions are visible.
- Keep optional public-paper evaluation cases separate from default synthetic
  replay cases.

---

## Testing Requirements

- Run `python3 -m py_compile paper_audit.py veritas/*.py tests/test_core.py`
  after backend edits.
- Run `python3 paper_audit.py --help` after CLI or entry-point edits.
- Run `veritas.evaluation.run_replay_suite()` after prompt/schema/risk-rule
  changes.
- Run `python3 -m pytest tests/test_core.py -q` when `pytest` is installed.

---

## Code Review Checklist

- Did the change preserve complete/limited/failed artifact distinctions?
- Did new tests avoid real third-party calls?
- Did changed prompt/schema/risk-rule behavior include replay evidence or an
  explicit note that evaluation was unavailable?
- Are new package boundaries added under `veritas/` rather than expanding the
  compatibility entry point?

## Scenario: Image Semantic Cache Resume Contract

### 1. Scope / Trigger

- Trigger: Image semantic analysis writes or reads resume/cache artifacts.
- This applies to hidden resume caches and user-visible `image_semantic_cache.json`.

### 2. Signatures

- `_image_semantic_cache_key(image_path, api_url=None, model=None, cache_version=None) -> str`
- `_load_merged_json_dicts(*paths) -> dict`
- `build_image_audit(..., semantic_cache=None, semantic_cache_save=None, ...) -> dict`

### 3. Contracts

- Cache keys must include the image fingerprint plus image semantic API endpoint,
  model, and `IMAGE_SEMANTIC_CACHE_VERSION`.
- Cache keys must not include raw API keys or secrets.
- Hidden resume cache and visible cache must be merged before image semantic
  analysis starts; hidden resume cache wins on key conflicts.
- Successful image semantic results must flush through `semantic_cache_save`
  immediately after each image so interrupted runs keep completed work.
- Provider error results must not be cached as successful semantic evidence.

### 4. Validation & Error Matrix

- Same image and same service context -> reuse cached result.
- Same image but changed endpoint/model/cache version -> call image semantic
  service again.
- Malformed or non-dict cache file -> ignore that file and continue with other
  cache sources.
- Cached result with `status == "error"` -> remove it and retry.

### 5. Good/Base/Bad Cases

- Good: A run interrupted after image 1 writes `image_semantic_cache.json`; the
  next run loads that entry and continues from image 2.
- Base: Visible cache has one key and hidden cache has another; both are used.
- Bad: Switching from one image semantic model to another reuses the old
  model's summary for the same image.

### 6. Tests Required

- Regression test that a model, endpoint, or cache-version change causes a fresh
  semantic call.
- Regression test that visible and hidden caches merge, with hidden cache taking
  conflict priority.
- Regression test that completed semantic results are flushed after each success.

### 7. Wrong vs Correct

#### Wrong

```python
cache_key = _image_file_fingerprint(image_path)
semantic_result = semantic_cache.get(cache_key)
```

#### Correct

```python
cache_key = _image_semantic_cache_key(image_path)
semantic_result = semantic_cache.get(cache_key)
```

## Scenario: HTML Follow-up Draft Workflow

### 1. Scope / Trigger

- Trigger: HTML reports generate PubPeer comments or journal letters through
  the local report action service.
- Also applies to browsing archived drafts from the HTML and Tk clients.
- This applies to article identity confirmation, selected evidence, custom
  user concerns, prompt construction, and persisted `followups/` artifacts.

### 2. Signatures

- `build_followup_generation_context(context, identity=None, selected_issues=None, custom_concerns=None, tone="conservative") -> dict`
- `build_followup_prompt(kind, context, language="zh", tone=None) -> list[dict]`
- `generate_and_save_followup_draft(kind, context, language="zh", identity=None, selected_issues=None, custom_concerns=None, tone="conservative", disclaimer_confirmed=False, timeout=None, edited_draft=None) -> dict`
- `generate_and_save_followup_draft_from_namespace(namespace, kind, context, language="zh", identity=None, selected_issues=None, custom_concerns=None, tone="conservative", disclaimer_confirmed=False, timeout=None, edited_draft=None) -> dict`
- `load_existing_followups(context, language="zh") -> dict`
- `load_followup_history(context, language="zh", *, revision=None) -> dict`
- Report action service routes:
  - `POST /generate`
  - `POST /followups`

### 3. Contracts

- HTML must require confirmation of title, journal, authors, DOI, year,
  selected evidence, tone, language, and manual-review disclaimer before
  generation.
- Before rendering a report with a run workspace, set `meta.followups_dir`
  to the absolute `<run_dir>/followups` path. Both the HTML action context and
  JSON must record it, even when the output stem is shared. Keep the legacy
  path for reports without a workspace. Verify by writing the same draft kind
  and language in multiple runs, reopening both clients, and checking the
  draft text, confirmed identity, and per-run generation log.
- For a changed draft of the same kind and language, archive the exact
  on-disk bytes under `followups/history/` before replacing the current
  file. Return and log `previous_draft_path` only when an archive was
  written. A backup failure must leave the draft, identity and log intact.
  Flush and sync each archive before publishing the new version.
- For a changed browser preview of the same kind and language, send
  `edited_draft` as a separate optional string in `POST /generate`. Keep
  it out of prompts and logs. If it differs from the new draft, return
  `paths.edited_draft_path` and record that path in the generation log.
  Reuse the disk archive if both edits have identical bytes.
- Coordinate readers and writers per directory across processes. Validate
  the log before changing files. Stage metadata and rollback copies on the
  same filesystem, then replace the live Markdown file last. Cache helpers
  that swallow I/O errors cannot confirm a successful save.
- Validate both JSON files before the model call and recheck them under
  the save lock afterwards. Release the lock while the model is running.
  On every open, resolve an interrupted `.followup-pending/` first. Its
  `draft.md` disappears at publication, including an explicit removal for
  identical text. While it remains, roll back only metadata still matching
  this attempt. Never restore over a later external edit to the draft.
- Follow-up generation must persist:
  - `followups/article_identity.json`
  - `followups/pubpeer_comment.<zh|en>.md`
  - `followups/journal_letter.<zh|en>.md`
  - `followups/followup_generation_log.json`
- `article_identity.json` must record `source: "html_confirmed"` and must not
  contain LLM API keys.
- Custom concerns must use `source: "user_added"` so they are not confused with
  automated findings.
- Prompt context must include article identity, selected evidence, custom
  concerns, language, tone, artifact type, and limited reasons when present.
- Existing drafts must be loadable through `POST /followups` when reopening an
  old HTML report while the local service is running.
- Keep the default `POST /followups` response unchanged. With `history: true`,
  require the report's `context.followups_dir` and inspect its `history/` under
  the same read lock and pending-save recovery as the live draft. An absent
  directory returns an empty list without creating files.
- List `versions` newest first for the requested language. Each entry has
  `id` (the backup basename), `kind`, `saved_at` (local ISO time with
  microseconds) and `source` (`disk`, `web`, `both` or `archive` for unknown).
  Use the timestamp from the backup name. Only use log paths to label
  recognized files. Load no draft bodies, article identity or live draft in
  this response.
- With `history: true` and a string `revision`, validate the exact basename,
  kind, language, timestamp and regular file again before returning `text`
  and `path`. The HTML preview uses a separate read-only field and discards
  late responses after selection or language changes. Preview never invokes
  a model, appends to the generation log or replaces the editable draft.
- Namespace-aware follow-up helpers live in `veritas/followups.py`; legacy
  wrappers must pass `globals()` so existing monkeypatches of
  `paper_audit.generate_followup_draft` and `paper_audit.LLM_MODEL` keep
  affecting formal saved drafts.

### 4. Validation & Error Matrix

- Missing manual-review confirmation -> `manual_review_confirmation_required`.
- `artifact_type == "failed"` -> `failed_report_followup_blocked`.
- Unsupported kind -> `unsupported action kind`.
- Non-string, non-null `edited_draft` -> `invalid_edited_draft`.
- Damaged log, failed backup, failed file replacement or conflicting edit
  -> report the error in both clients, preserve the current draft and undo
  metadata changes. Keep recovery copies if rollback fails.
- Damaged identity or log before generation -> abort without a model call.
  Unverifiable recovery data -> stop and report the recovery directory.
- Missing or damaged log during history lookup -> list intact backups with
  unknown source. Ignore links, directories and unrecognized names.
  A missing, mismatched or invalid revision, failed report or unreadable UTF-8
  body raises `ValueError` (HTTP 400). Show the error without loading live text.
- Local action service unavailable from HTML -> show service URL and
  `python paper_audit.py --serve-report-actions --report-actions-port <port>`.
- Limited report -> generation allowed, but prompt must request a scope
  limitation statement.

### 5. Good/Base/Bad Cases

- Good: User confirms identity, selects red-flag evidence, generates a Chinese
  PubPeer draft, and `followups/pubpeer_comment.zh.md` plus log metadata are
  written.
- Base: User reopens an old HTML report, starts the action service, and the page
  loads existing drafts from `followups/`.
- Reloading from an open report must retrieve the latest draft from disk,
  including a version just saved by the desktop app.
- Good: If the browser edit and disk draft share a backup, show it once with
  source `both`. Bad: a service without history support returns live drafts
  and the browser displays one as the selected historical version.
- Bad: A failed diagnostic report generates a journal letter or a draft is shown
  only in browser state without a Markdown artifact.

### 6. Tests Required

- HTML renderer test asserts identity fields, tone selector, evidence picker,
  manual confirmation, follow-up load URL, and startup command are present.
- Unit test blocks failed reports.
- Unit test requires manual-review confirmation.
- Unit test persists draft Markdown, article identity JSON, and generation log.
- Unit test prompt payload includes confirmed identity, selected evidence,
  `source=user_added` concerns, tone, and limited scope.
- Unit test loads existing follow-up artifacts.
- Test different disk and browser edits, identical retries, failed writes
  and truncated logs. Check prior bytes, log entries and both client reads.
  Race threads and separate processes. Every distinct generated version
  must appear in the archived sequence or as the current file.
- Force process exit after each replacement and partway through rollback.
  Check the reopened title, draft bytes and log length, then retry a save.
- Verify list and preview through both clients, including first read after a
  crash. Compare saved bytes before and after preview. Exercise malformed logs,
  mixed languages, missing files and links. A corrupt body must only affect
  that selection.

### 7. Wrong vs Correct

For historical drafts, passing a path from a request or log to
`Path(...).read_text()` bypasses the run and language checks. Use the shared
loader for both steps.

```python
versions = load_followup_history(context, "en")["versions"]
if versions:
    preview = load_followup_history(context, "en", revision=versions[0]["id"])
```

#### Wrong

```python
text = generate_followup_draft(kind, context, language=language)
return {"ok": True, "text": text}
```

#### Correct

```python
result = generate_and_save_followup_draft(
    kind,
    context,
    language=language,
    identity=payload.get("identity"),
    selected_issues=payload.get("selected_issues"),
    custom_concerns=payload.get("custom_concerns"),
    edited_draft=payload.get("edited_draft"),
    tone=payload.get("tone"),
    disclaimer_confirmed=bool(payload.get("disclaimer_confirmed")),
)
```

## Scenario: Local Web Runner Service Contract

### 1. Scope / Trigger

- Trigger: A local browser workbench starts real audit runs through the existing
  CLI and exposes run state, logs, config status, and recorded artifacts over
  localhost HTTP.
- Applies to `python paper_audit.py --serve-web`, not to cloud hosting or
  arbitrary filesystem browsing.

### 2. Signatures

- CLI:
  - `python paper_audit.py --serve-web [--web-port PORT] [--no-open]`
  - Audit subprocess command:
    `python paper_audit.py <input_path> --json --no-open [-o output] [--fresh]`
- HTTP routes:
  - `GET /`
  - `GET /health`
  - `GET /api/config`
  - `GET /api/runs`
  - `POST /api/runs`
  - `GET /api/runs/<run_id>`
  - `GET /api/runs/<run_id>/logs?offset=N`
  - `GET /api/runs/<run_id>/artifacts`
  - `POST /api/runs/<run_id>/cancel`
  - `POST /api/pick-path`
  - `GET /artifact/<run_id>/<kind>`
  - Shared report actions: `POST /generate`, `POST /followups`

### 3. Contracts

- Server must bind to `127.0.0.1` by default; do not add a public host option
  without a separate security review.
- `POST /api/runs` accepts only `input_path`, optional `output`, and `fresh`.
  The server always adds `--json --no-open`.
- Web Runner path resolution helpers live in `veritas/web_runner_paths.py` and
  remain re-exported through `paper_audit` for compatibility.
- If `input_path` is only a basename and does not exist in the service current
  working directory, the server may resolve it before spawning the CLI by doing
  a bounded local basename search. Search roots are the current working
  directory tree, the home directory itself without recursion, and common home
  subdirectories (`Desktop`, `Documents`, `Downloads`, `Videos`, `Pictures`)
  recursively. Do not add full-disk search or a browsable filesystem API.
- Basename resolution must happen before default output calculation so omitted
  output paths are derived from the resolved input's real parent directory.
- Explicit paths, including absolute missing paths and relative paths with a
  parent component, must be preserved unchanged and passed to the CLI.
- Only pure basename inputs may use the fallback search. Inputs containing
  `./`, `../`, `/`, or `\\` keep their explicit path meaning even when the path
  does not exist.
- Recursive fallback search must match filename literals, not glob patterns.
  Legal filenames containing `[`, `]`, `?`, or `*` must resolve only to exact
  same-name files.
- When `output` is omitted, the Web Runner must derive an output stem in the
  input's parent directory as `<project_name>_<YYYYMMDD-HHMMSS>/audit_report`
  and pass it through `-o`.
- The UI may show a client-side default output preview, but it must omit
  `output` from `POST /api/runs` unless the user explicitly selected an output
  directory. This keeps basename fallback authoritative: the backend resolves
  the input first, then derives the default output from the resolved input's
  real parent directory.
- The workbench may support client-side file/directory drag-and-drop, but it
  must only populate the existing `input_path` field; do not upload bytes or add
  a backend filesystem browser for this interaction.
- Drag-and-drop path extraction must prefer full local `file://` values from
  `text/uri-list` or `text/plain` before falling back to browser `File.name`,
  because `File.name` is not a usable audit path when the file is outside the
  repository working directory.
- The workbench may expose local picker buttons through `POST /api/pick-path`
  modes `input_file`, `input_directory`, and `output_directory`; this endpoint
  opens a native picker when available and returns one selected path, not a
  browsable directory listing.
- Primary input/output fields should be readonly display fields; users select
  with buttons or drag-and-drop.
- The current-run panel should surface the selected/running output path and
  render allowlisted artifact actions after completion.
- Run records may include a `summary` object derived from the recorded JSON
  artifact. Complete/limited artifacts read `llm_report.summary`,
  `llm_report.risk_level`, and `report_type`; failed artifacts read
  `failure.message`, `failure.capability`, `failure.error_class`, and
  `complete_report_generated`. Summary extraction must not add any new artifact
  file reads beyond the recorded complete/limited/failed JSON candidates.
- Failed and canceled runs may expose a retry action, but retry must call the
  same `POST /api/runs` path with the previous run's `input_path`, `output`,
  and `fresh` values; it must not bypass the single-active-run guard.
- Only one audit run may be active. Extra starts return HTTP 409 with
  `error: "busy"`.
- In the browser, `watchRun(run)` handles a new run, the running record from
  `GET /api/runs` after a reload, and the `active_run` returned with `busy`.
  Start from offset zero, disable duplicate starts, and schedule the next
  poll only after the current one settles. Stop on completion or `not_found`.
  On a switch, clear the previous timer and ignore late responses and errors
  from the old run so they cannot change the display or schedule another poll.
- In `readRunLogs()`, measure the distance to the bottom before appending plain
  text. Follow new lines only within 1 CSS pixel of the bottom to allow for
  fractional scroll positions. Replacing the log text clears the selection.
- While scrolled up, add `data.lines.length` to the pending count. The absolute
  offset can also include dropped lines. Keep their notice separate. Preserve
  the count across empty polls and completion, including the final log read.
  Clear it at the bottom and in `resetRunLog()` on a new run or launch failure.
- History is a convenience index at `.veritas_web/runs.json`; audit artifacts
  remain in the existing CLI output locations.
- Config status may report booleans such as `api_key_configured`; it must not
  include raw API keys or secret values.
- `refreshConfig()` uses `capabilities[*].ok` for configuration validity only.
  Show missing field names, keep optional package availability separate,
  and never imply a provider connection was tested.
- Artifact serving must be allowlisted by recorded run metadata. Valid kinds
  are `html`, `markdown`, `json`, and `folder`.

### 4. Validation & Error Matrix

- Empty `input_path` -> HTTP 400 `input_path_required`.
- Basename cannot be resolved -> HTTP 400 `input_path_not_found`, without
  spawning a subprocess.
- Basename resolves to multiple candidates -> HTTP 409 `ambiguous_input_path`
  with a small `candidates` list, without spawning a subprocess.
- Explicit relative missing paths such as `./paper.docx` -> preserve the path
  and let the CLI return its normal missing-path failure; do not convert the
  request into basename search.
- Active run exists -> HTTP 409 `busy`.
- Subprocess spawn failure -> HTTP 500 `start_failed`. Display the returned
  `run.message` and offer retry for that recorded run.
- Output directory creation failure -> HTTP 500 `output_prepare_failed`.
- Unsupported picker mode -> HTTP 400 `unsupported_picker_mode`.
- Picker canceled -> HTTP 400 `canceled`. Leave the selection, run, and
  report actions unchanged.
- Native picker unavailable -> HTTP 400 `picker_unavailable`. Keep picker
  and pre-run validation errors in `formError` beside the controls so they
  cannot replace an existing report or its links.
- Unknown run id -> HTTP 404 `not_found`.
- Unknown artifact kind -> HTTP 404 `unknown_artifact`.
- Recorded artifact path missing -> HTTP 404 `missing`.
- Port conflict -> process exits non-zero with guidance to use `--web-port`.

### 5. Good/Base/Bad Cases

- Good: User opens `/`, starts one directory audit, watches log polling, then
  opens recorded HTML/Markdown/JSON artifacts.
- Base: User cancels a run; the run becomes `canceled` and explains that rerun
  can reuse resume caches.
- Bad: Web API accepts an arbitrary file path under `/artifact` and returns its
  contents without being attached to a recorded run.

### 6. Tests Required

- CLI help exposes `--serve-web` and `--web-port`.
- Service mode loads runtime config and respects `--no-open`.
- Workbench HTML contains path input, output input, fresh checkbox, start,
  cancel, logs, config, and recent-runs regions.
- Workbench drag-and-drop tests assert the drop target, path extraction helper,
  directory-entry support, and `preventDefault()` navigation guard.
- Unit tests assert `file://` URI-list payloads decode to full local paths.
- Unit tests assert default output stem mapping and picker helper behavior.
- Workbench tests assert auto-previewed output is not submitted as an explicit
  output override; only user-selected output directories set the explicit
  output flag.
- Unit tests assert basename-only inputs resolve when there is exactly one
  match, reject missing basenames with `input_path_not_found`, reject duplicate
  basenames with `ambiguous_input_path`, preserve explicit paths, and pass the
  resolved path to the subprocess command.
- Unit tests assert `./paper.docx` remains an explicit path and filenames with
  glob metacharacters are matched literally during fallback search.
- Workbench tests assert current-run output/actions and retry helpers are
  rendered.
- Artifact discovery tests assert complete/limited JSON summaries are extracted
  from the formal `llm_report` payload and failed JSON summaries are extracted
  from the formal `failure` diagnostic payload.
- Config API/status does not serialize secret key values.
- Starting a run calls `subprocess.Popen` with the existing CLI plus
  `--json --no-open`, optional `-o`, and optional `--fresh`.
- A second active run is rejected; cancel calls `terminate()` and records
  `canceled`.
- Log offsets count all lines since the start. Keep the latest 2,000 lines.
  For an offset behind that window, return the retained lines and the exact
  missing count in optional `dropped`. Reject non-integer offsets with HTTP
  400 `invalid_offset`. Drain terminal output when `log_count > logOffset`.
- Exercise a failed and limited retry over an existing complete report.
  Compare each file with its pre-launch metadata and publish the finished
  state with only the files written by that run. Reopening the history index
  must not discover unchanged files on a completed retry.
- For each new Web Runner or desktop job, compare completed workspace
  manifests before and after execution. A workspace directory can predate
  its report. Match the run ID, outcome, and exact recorded shortcuts to
  the workspace copies. Preserve the selected output folder. If an indexed
  copy disappears, return `missing` and never open a later shared shortcut.
  Verify two jobs using one output stem, fresh and reloaded history, and
  all three diagnostic formats. Old records without a manifest retain
  their original paths.
- A history index I/O error warns once in the log. Keep monitoring the
  child and release the active slot even if its output directory vanishes.
- Reload during a running audit and check at least two log offsets, then
  confirm that the final report appears and the start button is enabled.
- Scroll up and select an earlier line. Verify that new lines preserve the
  position and selection. Check the count across multiple batches, an empty
  poll and a retention gap. Verify that scrolling to the bottom, End and the
  return button each clear the count and resume following.
- Artifact lookup rejects unknown or unrecorded kinds.

### 7. Wrong vs Correct

#### Wrong

```python
command = [sys.executable, "paper_audit.py", input_path, "--json", "--no-open"]
```

#### Correct

```python
resolved = resolve_web_runner_input_path(input_path)
if not resolved["ok"]:
    return resolved, 409 if resolved["error"] == "ambiguous_input_path" else 400
command = [sys.executable, "paper_audit.py", resolved["path"], "--json", "--no-open"]
```

## Scenario: Local Web Runner Visual Shell

### 1. Scope / Trigger

- Trigger: The local Web Runner presentation is polished without changing its
  audit routes, browser scripts, or artifact behavior.
- Applies to the static HTML and CSS returned by `web_runner_page_styles()` and
  `web_runner_page_body_markup()`.

### 2. Signatures

- `web_runner_page_styles() -> str`
- `web_runner_page_body_markup() -> str`
- `render_web_runner_page() -> str`

### 3. Contracts

- Existing behavior IDs such as `inputPath`, `outputPath`, `startBtn`,
  `cancelBtn`, `currentRun`, `reportPanel`, `log`, and `runs` must remain
  stable because browser scripts query them directly.
- Visual changes use local CSS tokens and static markup. Do not add remote
  fonts, images, analytics, packages, or network requests.
- The shell keeps the local-only status visible and presents inputs, current
  run state, report state, config cells, logs, and history as related cards.
- Before a run, keep the instructions visible and hide the empty current paths
  and report. Reveal each path when its value is present. Keep the feedback
  live region stable across polls that return the same message.
- While a run has no report type or artifact actions, keep logs adjacent
  to progress feedback. A recorded failure or cancellation still exposes
  retry even if it produced no files. Show a repeated summary/message once.
- Inputs (including the fresh-run checkbox), buttons, artifact links and populated logs use
  a 2px solid `:focus-visible` outline with a 2px offset. Forced colors can
  suppress box shadows, so the outline must work on its own.
- Add `tabindex="0"` when the first log lines arrive. Never move focus on
  append. Remove the tab stop when resetting for a new run or failed launch.
  Test Tab, PageUp, subsequent appends and End in narrow and wide windows.
- Place the pending count (`role="status"`) and a native “回到最新” button after
  the log so they never cover selectable text. Hide the button at zero and
  keep it out of the Tab order. Check Enter and Space. Return focus to the
  log when the focused button disappears at the bottom.
- A limited report keeps its own warning label and panel styling even when
  the process succeeded. Use `reportStateForRun(run)` in both the panel and
  history so a successful exit cannot turn limited coverage green. Preserve
  the text label in forced colors. A failed process without a diagnostic
  artifact must not be labelled as a diagnostic report.
- The diagnostic `risk_level` value `"failed"` represents an unavailable
  rating. Show an unrated label in the panel and omit the history risk badge.
  Preserve the recorded JSON and any actual rating.
- At widths up to 900px, place the current run immediately after the task
  controls, followed by configuration and history. Wider screens retain two
  independent columns. Reduced-motion users must not receive
  animation-dependent behavior.
- At widths up to 560px, path inputs occupy a full row before their picker
  controls, while action buttons share the available width.
- On wider screens, the path fields and adjacent picker buttons align at both
  edges. Keep the picker labels in sync with the instructions returned for
  `ambiguous_input_path` and `input_path_not_found`.

### 4. Validation & Error Matrix

- Missing visual marker -> test failure, without changing runtime API behavior.
- Missing behavior ID -> test failure because browser event wiring would break.
- Use opaque panels over a neutral background so card contrast does not
  depend on a blur effect or the content behind a panel.

### 5. Good / Base / Bad Cases

- Good: A skin pass changes colors, spacing, radii, and focus treatment while
  all existing IDs and scripts remain unchanged.
- Base: A browser without blur support still sees readable opaque cards.
- Bad: A visual redesign renames an ID or adds a remote asset to the local page.

### 6. Tests Required

- Rendered-page test asserts all behavior IDs remain present.
- Rendered-page test asserts the local brand/status marker, token, focus, and
  reduced-motion rules are present.
- Rendered-page test asserts the 560px path-row and action-button rules are
  present.
- Compile, CLI help, and the deterministic unit suite remain the release gate.

### 7. Wrong vs Correct

#### Wrong

```html
<button id="runAudit">Start</button>
<link rel="stylesheet" href="https://fonts.example.invalid/ui.css">
```

#### Correct

```html
<button id="startBtn" class="primary">开始审查</button>
<style>:root { --accent:#2563eb; }</style>
```

## Scenario: GitHub Actions Runtime Maintenance

### 1. Scope / Trigger

- Trigger: GitHub Actions emits a runtime deprecation annotation for a pinned
  action major.
- Applies to the deterministic workflow at `.github/workflows/ci.yml`.

### 2. Signatures

- Workflow action references use explicit major tags such as
  `actions/checkout@v5` and `actions/setup-python@v6`.

### 3. Contracts

- Keep the workflow provider-free and preserve its triggers, permissions,
  Python version, cache, compile, test, and CLI-help commands during a runtime
  maintenance bump.
- Prefer the smallest action-major upgrade that removes the warning. Do not
  change unrelated build behavior in the same commit.

### 4. Validation & Error Matrix

- Node 20 deprecation annotation -> upgrade the affected action major after
  checking its official runtime requirements.
- Workflow command failure after the upgrade -> revert the action-only commit
  and investigate the compatibility break separately.

### 5. Good / Base / Bad Cases

- Good: Checkout v5 and setup-python v6 run the existing job unchanged on the
  current hosted runner.
- Base: The job remains green with no provider credentials or networked audit
  steps.
- Bad: A runtime warning is ignored until GitHub removes the fallback, or an
  unrelated dependency and Python upgrade is bundled with the action bump.

### 6. Tests Required

- Text check confirms the selected action majors and existing workflow steps.
- GitHub Actions run passes and its annotations are reviewed.

### 7. Wrong vs Correct

#### Wrong

```yaml
- uses: actions/checkout@v4
- uses: actions/setup-python@v5
```

#### Correct

```yaml
- uses: actions/checkout@v5
- uses: actions/setup-python@v6
```

## Scenario: PEP 639 License Metadata

### 1. Scope / Trigger

- Trigger: Setuptools warns that the TOML-table `project.license` form is
  deprecated during package installation.
- Applies to package metadata in `pyproject.toml`.

### 2. Signatures

- `project.license = "MIT"`
- `project.license-files = ["LICENSE"]`
- `build-system.requires` includes `setuptools>=77.0.0`.

### 3. Contracts

- The SPDX expression must describe the existing license text and must not
  change the license itself.
- The build backend must be new enough to understand PEP 639 fields.
- Package name, version, dependencies, entry points, and runtime behavior stay
  unchanged.

### 4. Validation & Error Matrix

- Legacy license-table warning -> migrate to an SPDX string and license-files
  list.
- Build backend older than the metadata format -> require setuptools 77 or
  newer before building.
- Missing license file -> package metadata check fails rather than silently
  omitting the declared file.

### 5. Good / Base / Bad Cases

- Good: Editable installation succeeds without the old license-table warning
  and includes the existing `LICENSE` file.
- Base: CI runs the same compile, unit, and CLI checks after installation.
- Bad: A metadata migration changes the license text or introduces a version
  bump and publishing behavior in the same maintenance commit.

### 6. Tests Required

- Parse the TOML and assert the SPDX string, license file, and build-system
  requirement.
- Inspect CI installation logs for the removed legacy warning.
- Run the existing compile, unit, and CLI-help checks.

### 7. Wrong vs Correct

#### Wrong

```toml
license = {text = "MIT"}
```

#### Correct

```toml
license = "MIT"
license-files = ["LICENSE"]
```

## Scenario: Local Desktop GUI Contract

### 1. Scope / Trigger

- Trigger: A native desktop window starts real audit runs and exposes generated
  report outputs without requiring the user to open a browser.
- Applies to `python paper_audit.py --gui` and the installed `veritas-gui`
  console script.

### 2. Signatures

- CLI:
  - `python paper_audit.py --gui`
  - `veritas-gui`
- Entry points:
  - `gui_main() -> int`
  - `run_desktop_gui(history_path=None) -> int`
  - `desktop_gui_start_run(state, input_path, output="", fresh=False)`
  - `desktop_gui_run_summary(run) -> dict`
  - `desktop_gui_followup_context(run) -> dict`
  - `desktop_gui_generate_followup_draft(kind, run, language="zh", tone="conservative", timeout=None) -> dict`

### 3. Contracts

- The desktop GUI must be a native window, not a localhost browser page.
- The desktop GUI must reuse `WebRunnerState` for run start, cancellation,
  log polling, artifact discovery, summary extraction, and single-active-run
  behavior.
- The GUI may use `tkinter` because it is already a stdlib dependency used by
  path pickers; do not add Qt/Electron/Tauri/PyWebView without a separate
  dependency and packaging review.
- The GUI may use `tkinterdnd2` only for native file/directory drag-and-drop.
  If drag-and-drop registration fails, click-to-select controls must continue
  to work normally.
- Input and output path controls should be compact picker buttons, not editable
  text entry fields. Internal `StringVar` values still hold the exact paths for
  `WebRunnerState`.
- Empty output means "let `WebRunnerState` derive the output stem"; user-selected
  output directories should pass an explicit `<directory>/audit_report` stem.
- Dropping an input path sets the audit input. Dropping an output directory
  sets `<dropped-directory>/audit_report`; dropping an output file uses the
  file parent as the output directory.
- GUI config status may show readiness booleans and missing field names, but
  must not show raw API keys or secret values.
- Desktop GUI config status should be rendered as compact readonly status rows,
  not an editable log-style text box. If the row list grows, render it as
  compact chips so every capability remains visible in the sidebar.
- Desktop GUI may provide a local LLM settings dialog for `LLM_API_KEY`,
  `LLM_API_URL`, and `LLM_MODEL`. Saving must write those values to the
  existing local `config.py` format while preserving unrelated settings, apply
  them to the current GUI process, and rely on the normal runtime config loader
  so reopening the GUI loads the saved values by default.
- Desktop GUI chrome and dashboard labels should use short, consistent Chinese
  product labels such as `审计工作台`, `需处理`, `诊断报告`, and `暂无评分`;
  do not translate the primary GUI into English merely to match a visual
  reference. Raw logs and generated report content may keep their original
  audit language.
- Desktop GUI sidebar should avoid redundant section labels when the picker
  buttons are self-explanatory. Boolean run options should sit inline when
  space permits, and their checked indicator should use the app accent color
  rather than the platform default gray.
- Report actions exposed by the GUI are limited to recorded `html`,
  `markdown`, `json`, and `folder` artifact paths. In the desktop GUI these
  actions should sit with the report summary card, not as a separate verbose
  instruction area.
- Desktop GUI follow-up actions may generate PubPeer comments and journal
  letters directly from a completed report. They must read the recorded JSON
  artifact, build the same formal report action context used by HTML reports,
  call `generate_and_save_followup_draft(...)`, and persist drafts under the
  normal `followups/` directory. Do not add a second prompt/save path.
- `DesktopGuiApp.load_followup(kind, language)` must rebuild the context
  from the recorded report JSON and use `load_existing_followups` for the
  read-only preview. Loading a draft never generates text or appends a log entry.
- `open_followup_history(language)` lists metadata from `load_followup_history`.
  `preview_followup_version(language, version)` rebuilds the context from the
  current run and revalidates the selected ID before updating the log pane.
- Desktop GUI follow-up actions must be enabled only for successful complete or
  limited reports with a recorded JSON artifact. Failed diagnostic reports must
  remain blocked by `failed_report_followup_blocked`.
- Successful runs may auto-open the recorded HTML artifact by default. This
  must be user-disableable, must happen at most once per run id, and must use
  only the allowlisted artifact path discovered through `WebRunnerState`.
- The run log text widget must be read-only to the user; code may temporarily
  enable it only while appending log lines, then must restore disabled state.
- The desktop dashboard should parse existing `progress_bar(...)` log lines
  into a visible progress bar and current-stage label. This is presentation
  state only; it must not alter audit orchestration or subprocess output.

### 4. Validation & Error Matrix

- `tkinter` import failure -> return non-zero and print a concise
  `tkinter 不可用` message.
- No display server (`TclError: no display name`) -> return non-zero and print
  a concise GUI startup failure.
- Empty input path from GUI -> show an in-window error and do not call
  `start_run`.
- Drag-and-drop dependency unavailable -> no startup failure; picker buttons
  remain the fallback.
- `WebRunnerState.start_run` returns validation or busy errors -> surface the
  backend message in the GUI.
- Successful run with recorded HTML artifact and auto-open enabled -> open the
  HTML artifact once after terminal artifact discovery.
- Failed or canceled run -> do not auto-open HTML automatically; leave the
  recorded artifact buttons available when artifacts exist.
- Successful complete/limited run with recorded JSON artifact -> enable
  `写 PubPeer` and `写 Letter`.
- Failed diagnostic report -> keep `写 PubPeer` and `写 Letter` disabled; direct
  helper calls must still raise `failed_report_followup_blocked`.
- Artifact open failure -> show an in-window error.
- Malformed or unrelated log line -> do not update progress state.

### 5. Good/Base/Bad Cases

- Good: User runs `python paper_audit.py --gui`, selects a PDF, starts an
  audit, watches logs, and the successful HTML report opens automatically.
- Base: User runs the command on a headless machine; it exits cleanly with a
  display-related message instead of crashing.
- Base: User disables auto-open, then opens `HTML`, `Markdown`, `JSON`, or the
  output folder manually through allowlisted artifact buttons.
- Base: User clicks `写 PubPeer` after a successful report; the draft is saved
  to `followups/pubpeer_comment.zh.md` and previewed in the GUI log pane.
- Base: User drags a paper file onto the input picker and drags a folder onto
  the output picker; the GUI updates paths without exposing editable text boxes.
- Bad: GUI creates a second subprocess orchestration path or exposes arbitrary
  filesystem paths unrelated to recorded artifacts.
- Bad: GUI sends a separate ad hoc prompt for PubPeer/Letter or only displays a
  draft in memory without writing formal `followups/` artifacts.

### 6. Tests Required

- CLI help exposes `--gui`.
- `--gui` loads runtime config and routes through `gui_main` /
  `run_desktop_gui` without requiring a real window in tests.
- `pyproject.toml` declares `veritas-gui = "veritas.legacy:gui_main"`.
- `pyproject.toml` and `requirements.txt` include `tkinterdnd2`.
- Desktop helper tests assert blank output becomes `None` before calling
  `WebRunnerState.start_run`.
- Desktop helper tests assert path picker buttons update compact display text
  and drag-drop handlers update input/output paths.
- Desktop helper tests assert run logs return to read-only state after append.
- Desktop helper tests assert config status is compacted without leaking
  capability secrets and can render readonly status rows.
- Desktop helper tests assert local LLM settings persistence creates/updates
  `config.py` without deleting unrelated capability settings.
- Desktop helper tests assert progress log lines update the progress bar and
  stage label while unrelated log lines are ignored.
- Desktop helper tests assert only `html`, `markdown`, `json`, and `folder`
  artifacts are surfaced from run summaries.
- Desktop helper tests assert successful HTML auto-open happens once, can be
  disabled, and does not trigger for failed runs.
- Desktop helper tests assert follow-up context is built from recorded JSON
  artifacts, follow-up generation reuses `generate_and_save_followup_draft`,
  and PubPeer/Letter buttons enable only for successful JSON-backed reports.
- Full `tests/test_core.py` must still pass without opening a real window.

### 7. Wrong vs Correct

#### Wrong

```python
subprocess.Popen([sys.executable, "paper_audit.py", input_path])
```

#### Correct

```python
result, status = desktop_gui_start_run(self.state, input_path, output, fresh)
```

## Scenario: Direct Single-File Text Extraction

### 1. Scope / Trigger

- Trigger: A user passes a single file path rather than a directory.
- This applies to PDF, `.docx`, Excel, CSV, TXT, and Markdown direct inputs.

### 2. Signatures

- `SUPPORTED_TEXT_FILE_EXTENSIONS: set[str]`
- `extract_text_from_file(file_path, max_chars_per_file=None, use_mineru=False, mineru_lang="ch", output_dir=None) -> str`
- `run_audit(run_request, args) -> RunResult`

### 3. Contracts

- Direct `.pdf` input keeps the existing PDF/MinerU behavior.
- Direct non-PDF supported text inputs must use `extract_text_from_file()`, not
  `extract_pdf_text()`.
- Direct `.docx` input requires `python-docx`; direct `.xlsx`/`.xlsm` input
  requires `openpyxl`.
- Direct legacy binary `.doc` input is unsupported unless a real extraction
  dependency is added; it must fail clearly rather than being treated as PDF.
- Successful direct non-PDF extraction metadata must include:
  - `input_type: "file"`
  - `extractor: "single_file_multi_format"`
  - `extraction_method: "<suffix>_text"`
  - `total_chars`
  - `size_mb`

### 4. Validation & Error Matrix

- `.docx` with `python-docx` available -> complete extraction path.
- `.docx` without `python-docx` -> `missing_optional_dependency`.
- `.xlsx`/`.xlsm` without `openpyxl` -> `missing_optional_dependency`.
- `.doc` -> `unsupported_legacy_doc`, with hints to convert to `.docx` or PDF.
- Unsupported extension -> `unsupported_file_type`.
- Empty extracted body -> `no_extractable_text`.

### 5. Good/Base/Bad Cases

- Good: `python paper_audit.py manuscript.docx --json` extracts Word text and
  continues to the normal audit pipeline.
- Base: `python paper_audit.py paper.pdf` still uses the PDF/MinerU path.
- Bad: `manuscript.docx` reaches `extract_pdf_text()` or a `.doc` file produces
  a misleading PDF extraction failure.

### 6. Tests Required

- Unit/integration test that direct `.docx` uses `extract_text_from_file()` and
  does not call `extract_pdf_text()`.
- Unit/integration test that direct `.doc` fails with `unsupported_legacy_doc`.
- Full core test suite after changing input routing.

### 7. Wrong vs Correct

#### Wrong

```python
full_text, meta, raw_pdf = extract_pdf_text(str(input_path), max_chars=999999)
```

#### Correct

```python
full_text = extract_text_from_file(input_path, max_chars_per_file=None, use_mineru=False)
```

## Scenario: Cross-file Consistency Audit

### 1. Scope / Trigger

- Trigger: Directory audit has extracted text from the main paper plus
  supplements, data files, or other non-reference paper materials.
- This applies to deterministic cross-file checks for sample sizes, group
  labels, and supplementary figure/table references.

### 2. Signatures

- `build_cross_file_consistency_audit(file_entries, root_path=None) -> dict`
- `format_cross_file_consistency_markdown(audit) -> list[str]`
- `format_cross_file_consistency_html(audit) -> str`

### 3. Contracts

- The audit must not call third-party services, local LLMs, or OCR services.
- Results must be stored in `meta["cross_file_consistency_audit"]` and rendered
  in Markdown, HTML, and JSON artifacts.
- Single-file inputs or directories without cross-file material must return
  `status: "skipped"` instead of failing the run.
- Findings must include conflict type, severity, both source categories/files,
  both source excerpts, reason, and manual-check guidance.
- Wording must describe evidence conflicts or review needs, not misconduct
  conclusions.

### 4. Tests Required

- Sample-size mismatch across main text and supplement -> strong finding.
- Matching sample sizes -> no false positive.
- Noisy table/OCR mismatch -> weak finding, not strong.
- Control-group vs vehicle-group label inconsistency -> medium finding.
- Markdown, HTML, JSON/action context expose the audit.

## Scenario: Evidence Chain Audit

### 1. Scope / Trigger

- Trigger: A successful audit has extracted text plus any combination of LLM
  checks, local statistic results, reference/resource/image audits, or
  cross-file consistency findings.
- The deterministic evidence-chain audit must aggregate these signals into
  reviewable evidence clusters and check Methods -> Results ->
  Abstract/Conclusion support.

### 2. Signatures

- `build_evidence_chain_audit(full_text, file_entries, report, meta, stat_result) -> dict`
- `format_evidence_chain_audit_markdown(audit) -> list[str]`
- `format_evidence_chain_audit_html(audit) -> str`

### 3. Contracts

- Store the result in `meta["evidence_chain_audit"]`.
- Result fields:
  - `status`
  - `checked_files`
  - `cluster_count`
  - `finding_count`
  - `strong_count`
  - `medium_count`
  - `weak_count`
  - `clusters`
  - `claim_chain_findings`
  - `note`
- Do not call third-party services, text/image LLMs, OCR services, or
  imagedetector from this audit.
- Do not change LLM prompt/schema or risk-rule scoring for this audit; it is an
  ordering and evidence-selection layer.
- Wording must describe support gaps, review needs, or cross-paragraph
  inconsistencies, not misconduct conclusions.
- Markdown, HTML, JSON, action summary, and follow-up context must expose the
  audit. Strong evidence clusters should be selected by default in the HTML
  follow-up evidence picker.

### 4. Validation & Error Matrix

- Methods and Results sample sizes conflict in a shared experimental context ->
  strong finding.
- Methods and Results group labels conflict -> medium finding.
- Abstract/Conclusion strong wording lacks nearby Results support -> medium
  finding.
- Directory input with cross-file/LLM/image signals mentioning the same
  figure/table/sample context -> one evidence cluster.
- Single-file input -> run the narrower chain audit and explain the limited
  scope in `note`.
- No text and no aggregate signals -> `status: "skipped"`.

### 5. Good/Base/Bad Cases

- Good: Methods says `n=42`, Results says the same experiment has `n=24`, and
  the report lists a strong Methods -> Results chain finding.
- Base: Matching Methods and Results sample sizes produce no finding.
- Bad: A weak isolated signal is upgraded to a misconduct conclusion or changes
  the final risk score.

### 6. Tests Required

- Unit test Methods/Results sample-size mismatch.
- Unit test strong Abstract/Conclusion claim without Results support.
- Unit test same figure/table evidence from cross-file audit and LLM checks
  clusters together.
- Unit test consistent Methods/Results/Conclusion produces no finding.
- Renderer/action-context tests for Markdown, HTML, JSON-equivalent metadata,
  follow-up context, and default evidence selection.

### 7. Wrong vs Correct

#### Wrong

```python
report = apply_risk_rules(report, stat_result=stat_result, image_audit=meta.get("image_audit"))
report["risk_level"] = "严重证据冲突" if evidence_chain_audit["strong_count"] else report["risk_level"]
```

#### Correct

```python
report = apply_risk_rules(report, stat_result=stat_result, image_audit=meta.get("image_audit"))
meta["evidence_chain_audit"] = build_evidence_chain_audit(full_text, file_entries, report, meta, stat_result)
```

## Scenario: Audit Run Request/Result Seam

### 1. Scope / Trigger

- Trigger: CLI, Web Runner, or desktop GUI code needs to start a formal audit
  run and interpret the outcome.
- This applies to the stable request/result objects that cross entry-point seams
  before and after entering the legacy audit engine.

### 2. Signatures

- `veritas.run_types.RunRequest`
- `veritas.run_types.RunResult`
- `RunRequest.from_args(args) -> RunRequest`
- `RunRequest.to_args() -> argparse.Namespace`
- `run_audit(run_request: RunRequest, args=None) -> RunResult`

### 3. Contracts

- `RunRequest` and `RunResult` live in `veritas/run_types.py`, not inside
  `veritas/legacy.py`.
- `paper_audit.RunRequest`, `veritas.run.RunRequest`, and
  `veritas.run_types.RunRequest` must remain the same class object.
- `paper_audit.RunResult`, `veritas.run.RunResult`, and
  `veritas.run_types.RunResult` must remain the same class object.
- `RunRequest` must carry every option needed by the current engine, including
  output path, JSON output, resume/fresh flags, all reference/resource/image
  limits, LLM timeout/retry flags, and report action port.
- `run_audit(request)` must work without callers passing an argparse namespace.
  The temporary legacy namespace is created only inside the run seam.
- `RunResult.failed(...)` must copy failure fields without importing legacy
  rendering or failed-artifact helpers, so `run_types.py` stays dependency-light.

### 4. Validation & Error Matrix

- Missing `pdf_path` in `from_args` -> caller/parser error before constructing
  a formal run request.
- Unknown optional argparse fields -> use safe defaults matching CLI defaults.
- Omitted `args` in `run_audit` -> use `RunRequest.to_args()`.
- Existing callers passing both `run_request` and `args` -> still supported
  during legacy migration.
- Failed run result -> `outcome == "failed"`, `exit_code == 1`,
  `artifact_type == "failed"`, and structured `failure` fields are populated.

### 5. Good/Base/Bad Cases

- Good: Web Runner resolves a dropped file, builds a `RunRequest`, and starts
  `run_audit(request)` without knowing the legacy namespace shape.
- Good: GUI/Web code can inspect `RunResult.artifact_paths` and
  `RunResult.failure` without importing failed-artifact renderers.
- Base: CLI parses arguments, builds `RunRequest.from_args(args)`, and existing
  behavior is unchanged.
- Bad: A new GUI option is added only to argparse and not to `RunRequest`, so
  GUI/Web runs silently ignore it.

### 6. Tests Required

- Unit test `RunRequest.from_args()` maps every current CLI/Web/GUI run option.
- Unit test `RunRequest.to_args()` preserves legacy field names such as `json`.
- Integration-style unit test calls `run_audit(RunRequest.from_args(args))`
  without passing `args`.
- Package-boundary test asserts all compatibility exports refer to the same
  `RunRequest` and `RunResult` class objects.

### 7. Wrong vs Correct

#### Wrong

```python
result = run_audit(RunRequest.from_args(args), args)
```

#### Correct

```python
request = RunRequest.from_args(args)
result = run_audit(request)
```

## Scenario: Runtime Configuration Seam

### 1. Scope / Trigger

- Trigger: CLI, Web Runner, desktop GUI, preflight, or adapters need runtime
  configuration for third-party-backed audit capabilities.
- This applies to configuration schema, config/env loading, validation errors,
  and the temporary bridge that writes legacy module globals.

### 2. Signatures

- `veritas.runtime_config.CapabilityConfig`
- `veritas.runtime_config.RuntimeConfig`
- `veritas.runtime_config.default_runtime_config(defaults=None) -> RuntimeConfig`
- `veritas.runtime_config.load_runtime_config(config_module_name="config", env=os.environ, verbose=True, defaults=None, ...) -> RuntimeConfig`
- `veritas.legacy.apply_runtime_config(runtime_config) -> RuntimeConfig`

### 3. Contracts

- Configuration schema and loading logic live in `veritas/runtime_config.py`,
  not inside `veritas/legacy.py`.
- `paper_audit.RuntimeConfig`, `veritas.config.RuntimeConfig`, and
  `veritas.runtime_config.RuntimeConfig` must remain the same class object.
- `paper_audit.CapabilityConfig`, `veritas.config.CapabilityConfig`, and
  `veritas.runtime_config.CapabilityConfig` must remain the same class object.
- `load_runtime_config` must prefer explicit `config.py` values over
  environment variables, then defaults.
- The image semantic capability must accept both new
  `IMAGE_SEMANTIC_*` names and legacy `GLM_*` names.
- `legacy.default_runtime_config()` and `legacy.load_runtime_config()` may
  wrap the new module so monkeypatched legacy globals and tests remain
  compatible during migration.
- `apply_runtime_config` remains in `legacy.py` until provider calls no longer
  read legacy module globals.

### 4. Validation & Error Matrix

- Missing required Text LLM API key/url/model -> `missing_required_config`.
- Missing required MinerU token/base URL -> `missing_required_config`.
- Missing required image semantic API key/url/model -> `missing_required_config`.
- Invalid `LLM_TIMEOUT` or `LLM_RETRIES` -> keep defaults and optionally print
  the existing warning.
- Missing config module -> use environment/defaults without failing.

### 5. Good/Base/Bad Cases

- Good: `veritas.runtime_config.load_runtime_config(...)` can load from an
  injected env dict without importing `paper_audit` or touching legacy globals.
- Base: CLI calls `paper_audit.load_runtime_config()` and receives identical
  behavior through the legacy compatibility wrapper.
- Bad: A new config field is added to `config.py` handling but not represented
  in `RuntimeConfig`, making Web/GUI status checks diverge from CLI runs.

### 6. Tests Required

- Unit test config-module loading maps all required capability fields.
- Unit test environment-only loading works through `veritas.runtime_config`
  without legacy globals.
- Service-mode tests assert CLI/Web/GUI load runtime config before starting.
- Package-boundary test asserts compatibility exports refer to the same config
  class objects.

### 7. Wrong vs Correct

#### Wrong

```python
from veritas.legacy import RuntimeConfig
```

#### Correct

```python
from veritas.runtime_config import RuntimeConfig
```

## Scenario: Adapter Result Seam

### 1. Scope / Trigger

- Trigger: Any external audit capability adapter reports success, failure, or
  skipped status to orchestration code.
- This applies to production adapters, fake adapters, adapter-driven tests, and
  failed diagnostic conversion.

### 2. Signatures

- `veritas.adapter_types.AdapterResult`
- `veritas.adapter_types.MinerUAdapter`
- `veritas.adapter_types.TextLLMAdapter`
- `veritas.adapter_types.ReferenceLookupAdapter`
- `veritas.adapter_types.ImageSemanticAdapter`
- `veritas.adapter_types.ImageDetectorAdapter`
- `veritas.adapter_types.AuditAdapters`
- `AdapterResult.success(value=None, details=None) -> AdapterResult`
- `AdapterResult.failure(error_class, message, details=None) -> AdapterResult`
- `AdapterResult.skipped(reason, message, details=None) -> AdapterResult`
- `AdapterResult.to_dict() -> dict`

### 3. Contracts

- `AdapterResult`, adapter interface classes, and `AuditAdapters` live in
  `veritas/adapter_types.py`, not inside `veritas/legacy.py`.
- `paper_audit.AdapterResult`, `veritas.adapters.AdapterResult`, and
  `veritas.adapter_types.AdapterResult` must remain the same class object.
- `paper_audit.AuditAdapters`, `veritas.adapters.AuditAdapters`, and
  `veritas.adapter_types.AuditAdapters` must remain the same class object.
- `status == "success"` is the only truthy `ok` state.
- Failure and skipped results must carry `error_class`, `message`, and
  structured `details` without requiring callers to inspect provider-specific
  payloads.
- Fake adapter implementation classes live in `veritas/fake_adapters.py` and
  remain re-exported through `paper_audit` and `veritas.adapters` for
  compatibility.
- Production adapter implementation classes live in
  `veritas/production_adapters.py` and lazily resolve legacy provider
  functions when no injected callable is supplied.
- Production and fake adapters must implement the stable adapter interfaces and
  return `AdapterResult`.

### 4. Validation & Error Matrix

- Provider auth failure -> `AdapterResult.failure("provider_auth_failed", ...)`.
- Provider/network outage -> `AdapterResult.failure("provider_unavailable", ...)`.
- Unsupported content or intentionally skipped work -> `AdapterResult.skipped(...)`.
- Successful provider response -> `AdapterResult.success(value, details)`.

### 5. Good/Base/Bad Cases

- Good: Adapter-driven audit harness can fail a capability using only
  `AdapterResult` fields and emit failed diagnostics.
- Base: Production adapters wrap injected test functions without monkeypatching
  module globals.
- Bad: A provider-specific dict with `status == "error"` leaks through as a
  successful result and forces orchestration code to know provider schemas.

### 6. Tests Required

- Unit test success/failure/skipped constructors and `ok` semantics.
- Unit test fake adapters simulate auth, network, rate-limit, schema, and
  unsupported-content modes.
- Unit test production adapters wrap injected functions into `AdapterResult`.
- Package-boundary test asserts compatibility exports refer to the same
  `AdapterResult`, adapter interface, and `AuditAdapters` class objects.

### 7. Wrong vs Correct

#### Wrong

```python
return {"status": "error", "reason": "provider_unavailable"}
```

#### Correct

```python
return AdapterResult.failure("provider_unavailable", "provider request failed")
```

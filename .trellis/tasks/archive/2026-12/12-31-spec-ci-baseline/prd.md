# Establish Veritas specification and CI baseline

## Goal

Create an executable development baseline for the public Veritas repository.
The baseline records the current README, source layout, tests, recent commits,
and CI gap in a root `SPEC.md`, then adds a short deterministic CI workflow so
future academic-integrity audit changes have a repeatable gate.

## Requirements

* Inventory README, repository structure, test coverage, recent commits, and
  current CI status before implementation.
* Write root `SPEC.md` with goals, non-goals, decision gates, and a block table
  containing block number, goal, acceptance criteria, and status.
* Keep the first implementation block small and minute-scale. It must compile
  the Python sources, run the unit suite, and smoke-test CLI help in CI.
* Keep CI deterministic by avoiding real provider calls and secrets.
* Push the completed commit to `main` so the push workflow is triggered.
* Do not publish a release or create release artifacts.
* If a vendor-placeholder detection warning appears, stop and await oversight.

## Acceptance Criteria

* [x] `SPEC.md` documents the requested scope and the inventory snapshot.
* [x] `.github/workflows/ci.yml` runs compile, unit, and CLI-help checks on
  pushes to `main` and pull requests targeting `main`.
* [x] Local compile and CLI-help smoke checks pass without network access.
* [x] The repository commit is pushed to `origin/main` and the CI run can be
  located or its availability is recorded.
* [x] No release is created.

## Definition of Done

* Relevant backend conventions were read before editing.
* Short verification commands were run and their results recorded.
* The work commit is created by the main session and pushed to `main`.

## Out of Scope

* New audit detection logic or changes to provider adapters.
* Real Crossref, OpenAlex, PubMed, MinerU, LLM, or image-detector calls.
* Long-running paper audits, benchmark suites, packaging, or release work.

## Technical Approach

Use the existing `pyproject.toml` test extra and the current project quality
commands. The workflow installs the package with its test extra, runs
`py_compile`, `pytest tests/test_core.py -q`, and `python paper_audit.py --help`.
The root spec is a planning artifact and does not change runtime behavior.

## Decision (ADR-lite)

**Context**: The repository has a broad test suite but no tracked CI workflow,
and the Trellis command scripts were not runnable because their shared config
module was omitted by the root `config.py` ignore rule.

**Decision**: Restore the small Trellis config helper and add a single short
Python CI job. Keep provider integrations outside the default CI path.

**Consequences**: Pushes to `main` will receive an automated baseline check.
The first run depends on the repository's GitHub Actions permissions and
runner availability. Provider-backed behavior remains covered by fakes and
replay fixtures in later blocks.

## Technical Notes

* Repository root: `README.md`, `paper_audit.py`, `veritas/`, `tests/`.
* Test inventory at planning time: 304 `pytest` test functions in
  `tests/test_core.py`.
* The local environment has Python 3.14.10 and no installed `pytest`; CI will
  install the declared test extra.
* Existing quality commands are documented in
  `.trellis/spec/backend/quality-guidelines.md`.

## Block Plan

| Block | Goal | Acceptance | Status |
| --- | --- | --- | --- |
| B0 | Inventory repository and capture scope | README, structure, tests, commits, CI gap recorded in this task and `SPEC.md` | Done |
| B1 | Establish deterministic CI baseline | Workflow runs compile, unit tests, and CLI help on `main` pushes and PRs, without provider calls | Done (`9b7ebd6`, CI run `52953348754`) |
| B2 | Strengthen fake-adapter smoke coverage | Add small deterministic complete/failed artifact smoke cases and keep them under minute-scale execution | Planned |
| B3 | Improve evidence and resource audit observability | Extend structured artifacts and renderer checks with regression tests | Planned |
| B4 | Review and maintain provider boundary contracts | Update adapters, replay metadata, and specs only after B2/B3 evidence | Planned |

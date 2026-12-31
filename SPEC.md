# Veritas Development Specification

Status snapshot captured on 2026-12-31 at 10:47 UTC.

## Goal

Veritas is a public, open-source academic paper audit tool. It combines
deterministic code and evidence checks with optional third-party capabilities
for paper extraction, reference verification, image review, and language-model
analysis. The project must preserve reviewable evidence, distinguish complete,
limited, and failed artifacts, and keep provider-dependent behavior outside
the default deterministic test path.

The immediate delivery establishes a small development baseline. It records
the repository state and adds a short CI gate that can be triggered by a push
to `main`.

## Non-goals

* Declaring a paper fraudulent or replacing human editorial judgment.
* Adding new provider integrations or changing provider contracts in this
  baseline block.
* Calling Crossref, OpenAlex, PubMed, MinerU, an LLM, or an image detector in
  default tests or CI.
* Running long audits, benchmarks, or release packaging.
* Creating a release, tag, or distribution artifact.

## Decision gates

| Gate | Rule | Evidence |
| --- | --- | --- |
| DG-1 Determinism | Default verification uses local code, fakes, and replay data. | No provider credentials or network calls in the CI commands. |
| DG-2 Evidence safety | A malformed result cannot enter a complete report. | Strict schema and artifact distinctions remain covered by existing tests. |
| DG-3 Short feedback | Prefer unit tests, small samples, and minute-scale smoke checks. | CI runs compile, the unit suite, and CLI help only. |
| DG-4 Vendor placeholder stop | If a vendor-placeholder detection warning appears, stop and wait for oversight. | No retry is allowed after that warning. |
| DG-5 Delivery boundary | The work is committed and pushed to `main` to trigger CI. | The work commit and remote branch are recorded. No release is made. |

## Repository inventory

| Area | Current state |
| --- | --- |
| README | `README.md` documents the CLI, GUI, MinerU extraction, reference and image checks, reports, resume behavior, and follow-up drafts. |
| Entry points | `paper_audit.py` is the compatibility CLI entry point. `veritas/cli.py`, `veritas/run.py`, and `veritas/legacy.py` support the newer orchestration and GUI paths. |
| Source structure | `veritas/` contains 74 Python modules covering adapters, configuration, extraction, evidence, references, images, reports, resources, runtime state, and workspace artifacts. |
| Tests | `tests/test_core.py` contains 304 pytest test functions. Tests are designed around fake adapters and deterministic fixtures. |
| Configuration | Runtime configuration is read from local `config.py` or environment variables. Secrets are ignored by Git. |
| Documentation | Architecture decisions live under `docs/adr/`. Evaluation notes live under `docs/evaluation/`. Project-specific coding rules live under `.trellis/spec/`. |
| CI | No tracked GitHub Actions workflow existed at the inventory snapshot. |
| Git | The working branch was `main`, aligned with `origin/main`, and clean before this task. The latest eight commits were all dated 2026-06-21. |
| Recent head | `2811e56 docs: refresh cli usage options`. Previous commits include namespace lookup extraction, run-audit orchestration, and MinerU/table parsing refactors. |
| Workflow tooling | Trellis commands initially failed because `.trellis/scripts/common/config.py` was absent while the root ignore rule matched every `config.py`. The helper and a narrow negation rule are part of the baseline repair. |

## Block table

| Block | Goal | Acceptance | Status |
| --- | --- | --- | --- |
| B0 | Inventory and scope | This file records the README, structure, tests, recent commits, CI gap, and delivery gates. | Done |
| B1 | Deterministic CI baseline | `.github/workflows/ci.yml` runs `py_compile`, `pytest tests/test_core.py -q`, and `python paper_audit.py --help` on pushes to `main` and pull requests. It installs the declared test extra and performs no provider calls. | Done (`9b7ebd6`, CI run `52953348754`) |
| B2 | Fake-adapter artifact smoke coverage | A complete and a failed deterministic audit each produce the expected artifact family and workspace metadata within a minute-scale test. | Planned |
| B3 | Evidence and resource audit regression coverage | Small tests cover strict evidence schema, resource classification, and renderer sections without network calls. | Planned |
| B4 | Provider-boundary maintenance | Adapter, replay metadata, and versioned risk-rule contracts are reviewed after B2 and B3 evidence. | Planned |

## Verification policy

Each block should be implemented in a small change and checked immediately.
The default local sequence is

```text
python3 -m py_compile paper_audit.py veritas/*.py tests/test_core.py
python3 -m pytest tests/test_core.py -q
python3 paper_audit.py --help
```

The first command and CLI help smoke test are runnable in the current local
environment. The local environment does not have pytest installed, so the unit
suite is delegated to CI after the workflow installs the `test` extra.

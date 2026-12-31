# Modernize CI action runtimes

## Goal

Remove the GitHub Actions Node 20 deprecation warning from the deterministic
CI job by moving the checkout and Python setup actions to their Node 24 majors.
Keep the job commands, permissions, Python version, and provider-free boundary
unchanged.

## Requirements

* Upgrade `actions/checkout` from v4 to v5.
* Upgrade `actions/setup-python` from v5 to v6.
* Preserve the existing workflow triggers, permissions, cache, Python 3.11,
  compile, test, and CLI-help steps.
* Do not add secrets, provider calls, or release behavior.

## Acceptance Criteria

* [x] The workflow uses the two Node 24-compatible action majors.
* [x] Existing CI commands and permissions remain unchanged.
* [x] Local YAML text checks and `git diff --check` pass.
* [x] Pushed CI run `52955290734` passes without the Node 20 deprecation
  annotation. It surfaces separate setuptools license metadata warnings for a
  future maintenance step.

## Definition of Done

* One focused workflow commit is pushed to `main`.
* GitHub Actions is green and the warning result is recorded.

## Out of Scope

* Python version changes.
* New CI jobs, dependency updates, provider calls, or release automation.

## Technical Notes

* Workflow file is `.github/workflows/ci.yml`.
* Official action references were checked on 2026-12-31. The selected majors
  are checkout v5 and setup-python v6 because both use Node 24 while avoiding
  the newer setup-python ESM migration.

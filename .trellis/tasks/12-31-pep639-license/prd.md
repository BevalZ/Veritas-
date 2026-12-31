# Migrate license metadata to PEP 639

## Goal

Remove setuptools' deprecation warning during CI installation by replacing the
legacy TOML-table license metadata with the SPDX form defined by PEP 639.
Preserve the MIT license, package contents, and existing test workflow.

## Requirements

* Replace `project.license = {text = "MIT"}` with `project.license = "MIT"`.
* Declare `project.license-files = ["LICENSE"]`.
* Require setuptools `>=77.0.0` in the build system so the new metadata is
  understood by the build backend.
* Keep package name, version, dependencies, entry points, and CI commands
  unchanged.

## Acceptance Criteria

* [ ] `pyproject.toml` uses SPDX license metadata and an explicit build backend.
* [ ] Package metadata installation no longer emits the legacy license-table
  deprecation warning.
* [ ] Compile, CLI help, and `git diff --check` pass locally.
* [ ] Pushed CI passes and its install log is checked for the old warning.

## Definition of Done

* One focused packaging metadata commit is pushed to `main`.
* CI is green and no release artifact is created.

## Out of Scope

* Runtime dependencies, Python version support, version bumps, and publishing.
* Changes to the license text itself.

## Technical Notes

* Primary file is `pyproject.toml`.
* Setuptools' PEP 639 migration guide states that TOML-table license forms are
  deprecated and that SPDX strings plus `project.license-files` are supported
  from setuptools 77.0.0.

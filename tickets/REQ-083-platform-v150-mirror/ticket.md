---
id: REQ-083
title: "Mirror ags-platform v1.5.0 (shared desktop kit) and release 0.1.115"
kind: requirement
status: done
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-083/
branch: ticket/REQ-083-platform-v150-mirror
---

# Mirror ags-platform v1.5.0

`ags-platform v1.5.0` is an additive release: it ships the shared desktop kit
(a descriptor type plus presentational bar/panel components) in `kit/desktop/`,
in inert mode. No contract break: the existing unit entry point, ports,
adapters and `icons.json` are unchanged, so the engine's platform mirror moves
`v1.4.1 -> v1.5.0` in one pin-only change.

## Requirement

- `ansible/roles/ags_platform/vars/main.yml` `ags_platform_version` is `v1.5.0`;
  the verify mirror `verify_ags_platform_version` names `v1.5.0`; `pin-audit`
  ties both to the tuple.
- The composition fixture tuple pins `ags-platform: v1.5.0`; the unit pin
  assertions in `tests/unit/` follow.
- No active `v1.4.1` platform mirror remains in `ansible/` or `tests/`;
  historical CHANGELOG/ticket prose is untouched.
- No engine behavior change: the nine representative `verify_ags_platform_unit_files`
  still exist at `v1.5.0` (the kit is additive).
- Release engine `v0.1.115`; the composition can pin it.

## Acceptance

- [x] `make gates-pin` exits 0 with `platform=v1.5.0` — PASS.
- [x] `make assets-parity` exits 0 with 0 skipped tests — PASS.
- [x] Pin-only release proof per the Makefile pin-lane rule (`gates-pin` +
  `assets-parity` + `release-preflight`); the full `gates` is not required for a
  version/fixture-only change.
- [x] `make release-preflight TAG=v0.1.115` — every check PASS except the
  inherent worktree `branch` check (expected `main`).
- [x] Annotated tag `v0.1.115` created, `main` fast-forwarded/pushed with it.

## Closure evidence

- `pin-audit: PASS (assets=v1.2.1, contracts=v0.14.0, platform=v1.5.0, apps=7,
  skins=5, targets=10, artifacts=2)`.
- `assets-parity: PASS (10 tests, 0 skipped)` against
  `dotfiles-assets @ v1.2.1`.
- `make gates-pin` → exit 0 (`pin-audit` PASS, `ruff` clean, `docs-check`
  silent pass, `ci-gates-parity` PASS).
- `make release-preflight TAG=v0.1.115` → worktree/version/tag/tag-local/
  tag-remote/changelog/lock/pin-audit/ci-gates-parity/docs-check/release-tests
  all PASS (`50 passed, 2 skipped`); only `branch` fails by construction inside
  the worktree (`ticket/REQ-083-platform-v150-mirror`, expected `main`).
- Targeted unit assertions touched by the mirror pass:
  `test_ags_platform_role.py` (19 passed together with
  `test_verify_role.py::TestVerifyAgsPinMirror` and
  `test_ags_apps_units_role.py::TestRoleStructure::test_role_consumes_the_program_tuple_not_a_second_pin`),
  and `test_ags_apps_units_role.py::TestRoleExecution::test_all_seven_apps_install_the_full_topology`
  (asserts the shared shortcut resolves `<install>/ags-platform/v1.5.0`).

## Evidence

- `ags-platform v1.5.0` is an annotated tag:
  `git -C ../ags-platform rev-parse -q --verify v1.5.0^{tag}` →
  `59c80bc090bc36a29bc6cca5c928d221a54b84be`.
- `ags-platform v1.5.0` commit:
  `git -C ../ags-platform rev-parse v1.5.0^{commit}` →
  `265edb3d18b952d29d6d124474a0c55a7b1b81bc`.
- All nine `verify_ags_platform_unit_files` entries exist at `v1.5.0`
  (`git cat-file -e v1.5.0:<path>` for each).

## Deviations

- Pre-existing, unrelated failures on the base commit:
  `tests/unit/test_verify_role.py::TestVerifyAutostartLaunchPolicy` (3 tests)
  fails because `_build_provisioned_layout` writes
  `assets/<tag>/icons/schema.json` with `schema_major: 1`
  (`tests/unit/test_verify_role.py:5774-5775` on `main`), while verify supports
  icons `schema_major 2`. The diff against `main` touches only the three
  platform-version lines in that file, so the failure is not caused by this
  mirror. Left untouched (out of scope).
- `make release-preflight` reports the worktree `branch` check as FAIL by
  construction until the merge to `main`.

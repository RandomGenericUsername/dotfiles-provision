---
id: REQ-083
title: "Mirror ags-platform v1.5.0 (shared desktop kit) and release 0.1.115"
kind: requirement
status: in-progress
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

- [ ] `make gates-pin` exits 0 with `platform=v1.5.0`.
- [ ] `make assets-parity` exits 0 with 0 skipped tests.
- [ ] Pin-only release proof per the Makefile pin-lane rule (`gates-pin` +
  `assets-parity` + `release-preflight`); the full `gates` is not required for a
  version/fixture-only change.
- [ ] `make release-preflight TAG=v0.1.115` — every check PASS except the
  inherent worktree `branch` check (expected `main`).
- [ ] Annotated tag `v0.1.115` created, `main` fast-forwarded/pushed with it.

## Closure evidence

<!-- Filled at close. -->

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

<!-- Filled at close. -->

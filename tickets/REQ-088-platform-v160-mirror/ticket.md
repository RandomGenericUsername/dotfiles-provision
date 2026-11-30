---
id: REQ-088
title: "Mirror ags-platform v1.6.0 (desktop panel kit) and release 0.1.120"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-088/
branch: ticket/REQ-088-platform-v160-mirror
---

# Mirror ags-platform v1.6.0

`ags-platform v1.6.0` is an additive release: it ships the desktop panel kit
(ten panel definitions plus presentational components) under `kit/desktop/`, in
inert mode. No contract break: the unit entry point, ports, adapters and
`icons.json` are unchanged, so the engine's platform mirror moves
`v1.5.0 -> v1.6.0` in one pin-only change.

## Requirement

- `ansible/roles/ags_platform/vars/main.yml` `ags_platform_version` is `v1.6.0`;
  the verify mirror `verify_ags_platform_version` names `v1.6.0`; `pin-audit`
  ties both to the tuple.
- The composition fixture tuple pins `ags-platform: v1.6.0`; the unit pin
  assertions in `tests/unit/` follow.
- No active `v1.5.0` platform mirror remains in `ansible/` or `tests/`;
  historical CHANGELOG/ticket prose is untouched.
- No engine behavior change: the nine representative `verify_ags_platform_unit_files`
  still exist at `v1.6.0` (the kit is additive).
- Release engine `v0.1.120`; the composition can pin it.

## Acceptance

- [ ] `make gates-pin` exits 0 with `platform=v1.6.0`.
- [ ] `make assets-parity` exits 0 with 0 skipped tests.
- [ ] Pin-only release proof per the Makefile pin-lane rule (`gates-pin` +
  `assets-parity` + `release-preflight`); the full `gates` is not required for a
  version/fixture-only change.
- [ ] `make release-preflight TAG=v0.1.120` — every check PASS except the
  inherent worktree `branch` check (expected `main`).
- [ ] Annotated tag `v0.1.120` created, `main` fast-forwarded/pushed with it.

## Evidence

- `ags-platform v1.6.0` is an annotated tag:
  `git -C ../ags-platform rev-parse -q --verify v1.6.0^{tag}` →
  `d9a5d26fad609c08715706395285957563834f61`.
- `ags-platform v1.6.0` commit:
  `git -C ../ags-platform rev-parse v1.6.0^{commit}` →
  `934aca5e7e5c382f133eee5e467cda78e3f3ed69`.
- All nine `verify_ags_platform_unit_files` entries exist at `v1.6.0`
  (`git cat-file -e v1.6.0:<path>` for each).

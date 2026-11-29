---
id: REQ-072
title: "Mirror contracts v0.14.0 (additive surface.overlay) and release 0.1.104"
kind: requirement
status: done
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-072/
branch: ticket/REQ-072-contracts-v0140
---

# Mirror contracts v0.14.0

`dotfiles-assets v1.0.0` vendors `contracts v0.14.0`; its ancestor `v0.23.0`
moved the skins canonical contract tag from `v0.12.0` to `v0.14.0` (additive
`surface.overlay`). The composition is adopting the corpus, so the composition
tuple and the engine move `contracts v0.12.0 -> v0.14.0` together.

## Requirement

- The composition fixture tuple pins `contracts: v0.14.0`; both engine mirrors
  that `pin-audit` ties to that tuple (`verify_generation_contract_tag`,
  `verify_skins_expected_contract_tag`) name `v0.14.0`.
- The vendored test fixture moves to `tests/fixtures/contracts/v0.14.0/` with
  the five schema digests re-pinned from the contracts tag.
- No active `v0.12.0` mirror remains in `ansible/` or `tests/`; historical
  CHANGELOG/ticket prose is untouched.
- The contracts change is additive (`surface.overlay` optional), so the
  required six surface roles, the seven-path host allowlist and the rest of the
  pin set stay.
- Release engine `v0.1.104`; the composition can pin it.

## Acceptance

- [x] `make gates-pin` exits 0 with `contracts=v0.14.0`.
- [x] `make assets-parity` exits 0 with 0 skipped tests.
- [x] `make gates` exits 0.
- [x] Annotated tag `v0.1.104` created, `main` fast-forwarded/pushed with it.

## Closure (2026-11-29)

- Released as `v0.1.104` (`f6f78e3` implementation commit; tag on the closure
  commit that carries this evidence).
- Pin-only gates (`make gates-pin`) RC 0: pin-audit PASS
  (`assets=v1.0.0, contracts=v0.14.0, platform=v1.2.0, apps=7, skins=5,
  targets=10, artifacts=2`), ruff clean, docs-check PASS, CI parity PASS.
- Assets parity (`make assets-parity`) RC 0:
  `PASS assets-parity: 10 tests executed, 0 skipped` against
  `dotfiles-assets @ v1.0.0`. The REQ-071 deviation is resolved: the tag is now
  published on origin.
- Full gates (`make gates`) completed all five members with no failure output:
  test `1113 passed, 35 skipped, 90 deselected`; lint `All checks passed!`;
  hermetic `1110 passed, 38 skipped, 90 deselected`; `uv lock --check`
  `Resolved 33 packages`; docs-check silent pass. `make` stops at the first
  failing member, and no `make: *** ... Error` line appears, so the chain ran
  to completion; the tail members were re-run directly for an explicit code:
  `make docs-check lock-check` RC 0.
- `make release-preflight TAG=v0.1.104` → 11 PASS / 1 FAIL where the sole
  failure is `branch` (`on ticket/REQ-072-contracts-v0140, expected main`),
  which is inherent to the worktree release flow; version, tag-local,
  tag-remote, changelog, lock, pin-audit, CI parity, docs-check and the
  release-tests all PASS.

## Deviations

- `make assets-parity` previously failed closed at the `v1.0.0` clone
  (REQ-071); upstream published the tag, so this release runs the real 10
  parity tests with 0 skips. Nothing to deviate from.
- `dotfiles-v3`'s `dotfiles/provisioning/installer.pin` still reads `v0.1.102`
  in both `main` and the `REQ-149` worktree; moving it to `v0.1.104` is the
  composition's change, not this repo's.

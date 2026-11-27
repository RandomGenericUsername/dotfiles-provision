---
id: REQ-072
title: "Mirror contracts v0.14.0 (additive surface.overlay) and release 0.1.104"
kind: requirement
status: in-progress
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

- [ ] `make gates-pin` exits 0 with `contracts=v0.14.0`.
- [ ] `make assets-parity` exits 0 with 0 skipped tests.
- [ ] `make gates` exits 0.
- [ ] Annotated tag `v0.1.104` created, `main` fast-forwarded/pushed with it.

---
id: REQ-076
title: "Mirror itr's contract version literally (not the tool tag) and release 0.1.108"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-076/
branch: ticket/REQ-076-itr-contract-mirror
---

# Mirror itr's contract version literally

The verify role derived `verify_itr_contract_version` from the itr TAG
(`v0.5.0 -> 0.5.0`), but itr's `cli-invocation-contract` pin is `v0.2.0`
(its own pyproject). The derivation only ever worked because `itr v0.2.0`
happened to pin contract `0.2.0`; the v0.5.0 release exposed it at the first
real provision (`itr --version` reports `0.5.0 contract 0.2.0`).

The fix mirrors the contract literally: `verify_itr_contract_version: "0.2.0"`
with a comment that it is the tool's pinned contract, not the tag. `weg`
(0.2.0/0.2.0) and `tpr` (version-only output) are unaffected.

## Acceptance

- [x] `verify_itr_contract_version` is the literal `0.2.0`.
- [x] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.108` clean.
- [x] Annotated tag `v0.1.108` created, `main` fast-forwarded/pushed.
- [ ] The bootstrap re-run passes the verify gate.

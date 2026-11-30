---
id: REQ-084
title: "Fix the verify fixture's icons schema_major (1 -> 2) and release 0.1.116"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-084/
branch: ticket/REQ-084-verify-fixture-icons
---

# Fix the verify fixture's icons schema_major

The synthetic provisioned layout in `tests/unit/test_verify_role.py`
(`_build_provisioned_layout`) still wrote `icons/schema.json` with
`schema_major: 1`, while verify supports `schema_major 2` since the AD-12
window moved (REQ-075). The autostart/verify tests were red on main; the
pin-only lane never ran them. The fixture now writes 2, matching the
supported window.

## Acceptance

- [x] the fixture writes icons `schema_major 2`; the autostart/verify tests pass.
- [x] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.116` clean.
- [x] Annotated tag `v0.1.116` created, `main` fast-forwarded/pushed.

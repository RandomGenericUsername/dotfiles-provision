---
id: REQ-086
title: "Update the verify icons fixture to the v2 @surface samples and release 0.1.118"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-085/
branch: ticket/REQ-085-skin-fixture-overlay
---

# Update the verify icons fixture to the v2 samples

The synthetic icons cache wrote the pre-v2 bare names, while
`verify_icons_samples` now names the schema_major 2 `@surface` artifacts
(REQ-078). The autostart/verify tests failed at `Assert rendered icons exist`
even though the real machine renders them. The fixture now writes (and the
test expects) the 13 current samples.

## Acceptance

- [ ] the fixture writes the 13 `@surface` samples; the test expects them.
- [ ] the autostart/verify tests pass.
- [ ] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.118` clean.
- [ ] Annotated tag `v0.1.118` created, `main` fast-forwarded/pushed.

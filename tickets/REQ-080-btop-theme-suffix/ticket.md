---
id: REQ-080
title: "Normalise the btop color_theme filename (.theme suffix) in verify and release 0.1.112"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-080/
branch: ticket/REQ-080-btop-theme-suffix
---

# Normalise the btop color_theme filename

btop's `color_theme` names the theme WITHOUT the `.theme` suffix (btop appends
it while scanning its theme dirs). The studio now writes `colors.btop`, but
verify statted the raw name (`themes/colors.btop`), so the wait/stat could
never resolve; the old host passed only because the setting used to carry the
extension. Verify now normalises the selected name to the on-disk filename
(`.theme` appended when absent) before waiting/statting.

## Acceptance

- [x] verify waits/stats `themes/<name>.theme` for both name forms.
- [x] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.112` clean.
- [x] Annotated tag `v0.1.112` created, `main` fast-forwarded/pushed.
- [ ] The bootstrap re-run passes the btop theme verify.

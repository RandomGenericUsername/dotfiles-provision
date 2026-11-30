---
id: REQ-077
title: "Allow the surface.overlay token paths in the skin-template verify and release 0.1.109"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-077/
branch: ticket/REQ-077-overlay-token-paths
---

# Allow the surface.overlay token paths

contracts v0.14.0 adds the optional `surface.overlay` role; the skins corpus
(v1.2.0) ships `ags-wallpaper-selector.gtk.css.j2`, whose
`{{SKIN_SURFACE_OVERLAY_*}}` placeholders resolve from that role. The verify
allowlist (`verify_skins_token_paths`) did not list the overlay paths, so the
first real provision failed at:

```
verify : Assert every deployed skin template carries resolvable v2 token placeholders
```

This adds the seven overlay paths (bg, border, border-width, radius, padding,
shadow, blur); the manifest check already tolerates the optional role.

## Acceptance

- [ ] `verify_skins_token_paths` lists `surface.overlay.{bg,border,border-width,radius,padding,shadow,blur}`.
- [ ] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.109` clean.
- [ ] Annotated tag `v0.1.109` created, `main` fast-forwarded/pushed.
- [ ] The bootstrap re-run passes the skin-template verify.

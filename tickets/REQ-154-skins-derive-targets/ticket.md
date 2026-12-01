---
id: REQ-154
title: "Derive the skin CSS target set instead of listing it in verify"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-154/
branch: ticket/REQ-154-skins-derive
---

# Derive the skin CSS target set instead of listing it in verify

`ansible/roles/verify/vars/main.yml` `verify_skins_template_files` is a
hand-written list of the ten `<configDir>.gtk.css.j2` targets (seven AGS apps +
`gtk3`/`gtk4`/`wlogout`), and `scripts/pin-audit.py` carries the same list a
second time. `apps.yaml` already owns which apps exist, so the engine keeps a
second inventory of the composition and a new app (or `configDir` rename) fails
deploy until the list is edited. The same duplication caused two failures in
this program.

## Requirement

1. ONE derivation rule: every app in the composition's `apps.yaml` yields
   `<configDir>.gtk.css.j2`; plus the fixed **non-app** targets the skin class
   declares as data (`skins/schema.json` `frozen.non_app_targets`: gtk3, gtk4,
   wlogout), read from the deployed schema — never name-matched in the engine.
2. `verify` asserts the derived target set equals the deployed
   `skins/templates/*.gtk.css.j2` files exactly (no extras, none missing) and
   that every app's `configDir` target exists. A missing or extra template fails
   with a message naming the derived and found sets.
3. `scripts/pin-audit.py` stops carrying the ten names: it asserts the verify
   vars still DERIVE (a Jinja expression from the app list + the class data) and
   that no list of `.gtk.css.j2` names has crept back into the role vars.
4. The skin-plane fixtures derive their deployed templates from the app-list
   fixture, and tests prove: an eighth app in the fixture `apps.yaml` derives its
   target with no list edit; a missing template fails; an extra template fails.
5. README/Makefile comments describe the derived set.

## Acceptance

- [ ] `grep -rn "ags-btop-studio.gtk.css.j2\|wlogout.gtk.css.j2" ansible/roles/verify` is empty.
- [ ] `make gates-pin` green (`targets=derived`).
- [ ] `pytest tests/unit/test_verify_role.py::TestVerifySkinPlane` green.
- [ ] `make release-preflight` green on the release commit (dirty/branch checks
      aside before the merge).
- [ ] Annotated PATCH tag, `main` and tag pushed; composition pins reported, not
      edited.

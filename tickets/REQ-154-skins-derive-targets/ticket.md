---
id: REQ-154
title: "Derive the skin CSS target set instead of listing it in verify"
kind: requirement
status: done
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

- [x] `grep -rn "ags-btop-studio.gtk.css.j2\|wlogout.gtk.css.j2" ansible/roles/verify` is empty.
- [x] `make gates-pin` green (`targets=derived`, EXIT=0).
- [x] `pytest tests/unit/test_verify_role.py::TestVerifySkinPlane` green (20 passed).
- [x] `make release-preflight` PASS (12 checks) on the release commit.
- [x] Annotated PATCH tag `v0.1.121` (`35019dc`), `main` and tag pushed;
      composition pins reported, not edited (assets `v1.3.0`, installer.pin
      `v0.1.121`).

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.3.0, contracts=v0.14.0, platform=v1.6.0, apps=7,
                    skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.121 BRANCH=ticket/REQ-154-skins-derive -> EXIT=0
  release-preflight: PASS (12 checks); no tag was created
pytest TestVerifyVars + test_pin_audit -> 58 passed
pytest TestVerifySkinPlane -> 20 passed
  (derived eighth app `ags-newness.gtk.css.j2`; missing template fails;
   extra `ags-retired.gtk.css.j2` fails; schema without frozen.non_app_targets fails)
git tag -n1 v0.1.121 -> v0.1.121  dotfiles-provision v0.1.121: derive the skin CSS target set
```

Pre-existing failures (identical on `main` before this change, unrelated):
`TestVerifyAssetsSchemaWindow` (2) and `TestAssetsSchemaContract` (5) — the
synthetic assets fixture declares `icons/schema_major 1` while the consumer
supports 2.

---
id: REQ-155
title: "Compose icon-consumer declarations and gate icons.json / wlogout renders against the corpus"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-155/
branch: ticket/REQ-155-icon-corpus-consumers
---

# Compose icon-consumer declarations and gate the corpus projections

BUG-003 was the same class twice: an `icons.json` that did not match the
corpus mapping (a hand-maintained manifest) and a consumer tree that could name
art the corpus does not ship. This change makes the deployed corpus
`<install>/icon-mappings/icons.yaml` the only authority at provision time.

## Requirement

1. Fix the red icon-schema fixtures: the consumer support window is
   `icons: 2`, so `TestAssetsSchemaContract` and `TestVerifyAssetsSchemaWindow`
   must build schema_major-2 checkouts/deployments.
2. Mirror the released tags in the engine: dotfiles-assets `v1.4.1`,
   ags-platform `v1.8.1`, and the six consuming app tags (bar `v0.7.0`,
   notifications `v0.5.3`, clipboard `v0.7.5`, wallpaper-selector `v0.6.30`,
   capture `v0.7.4`, icme `v0.16.0`; btop unchanged).
3. `verify` asserts the deployed platform unit's `icons.json` is exactly the
   projection of the deployed corpus: groups copied verbatim,
   `schemaVersion: 2`, `json.dumps(indent=2, sort_keys=True)` + trailing
   newline. The live `current/icons/icons.json` must match too when the layer
   exists. A mismatch names the platform and corpus tags.
4. A new `icon_consumers` role composes
   `<install>/icon-consumers/<id>.yaml` from (a) every installed app tag with
   `icon-consumers.yaml` at its root and (b) the composition's
   `manifests_dir/icon-consumers.yaml` list, split per consumer. It validates
   every declared group/surface against the deployed corpus and fails naming
   the consumer id, group and surface.
5. `verify` derives the expected consumer-id set from the units + the
   composition list (no hand list), asserts the directory is exactly that set,
   and re-validates every composed file.
6. `verify` asserts every single-surface `wlogout` group variant `output`
   exists under `<state>/dotfiles/current/icons/` and names the missing file.
7. The role is placed after `ags-apps-units` and before `verify`; the
   playbook-order test is updated.

## Acceptance

- [x] `TestAssetsSchemaContract` + `TestVerifyAssetsSchemaWindow` green (17 passed).
- [x] `make gates-pin` green (`assets=v1.4.1`, `platform=v1.8.1`).
- [x] new role/gate tests green (24 passed: compose, validation negatives,
      projection positive/negative, wlogout missing file, idempotent role run).
- [x] `TestVerifyVars`, `test_pin_audit`, `make release-preflight` pass.
- [x] full `make test` green (1145 passed, 35 skipped, 90 deselected).
- [x] Annotated PATCH tag `v0.1.122`; engine pin values reported for the
      composition (`installer.pin: v0.1.122`, platform `v1.8.1`, assets
      `v1.4.1`).

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.4.1, contracts=v0.14.0, platform=v1.8.1, apps=7,
                    skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.122 (on main) -> PASS (12 checks)
make test -> 1145 passed, 35 skipped, 90 deselected in 3464.27s (0:57:44)
pytest TestVerifyVars + test_pin_audit + test_icon_consumers_role +
       test_bootstrap_playbook + test_composition_seam -> 145 passed
pytest TestAssetsSchemaContract + TestVerifyAssetsSchemaWindow -> 17 passed
git tag -n1 v0.1.122 -> v0.1.122  dotfiles-provision v0.1.122: compose icon consumers and gate the corpus projections
tag object 57ab1903575081d563687b1bf259674abb79c11a -> commit 4b0934996c200f655152532b3bff51d067784b1f
```

Composition pin values for the mechanical bump (reported, not edited here):

```text
dotfiles/provisioning/installer.pin: v0.1.122
dotfiles/provisioning/program-tuple.yaml: ags-platform v1.8.1,
  dotfiles-assets v1.4.1, contracts v0.14.0
dotfiles/provisioning/assets.yaml: tag v1.4.1
dotfiles/provisioning/apps.yaml: bar v0.7.0, notifications v0.5.3,
  capture v0.7.4, clipboard v0.7.5, wallpaper-selector v0.6.30,
  icme v0.16.0, btop-theme-studio v0.5.2
dotfiles/provisioning/icon-consumers.yaml: required (non-AGS consumers)
```

Observed upstream caveat: the released `ags-platform v1.8.1` `icons.json`
(32514 bytes) is still the projection of `dotfiles-assets v1.3.0`, not
`v1.4.1` (33418 bytes). The new projection gate therefore fails a real
provision of the `v1.8.1` + `v1.4.1` tuple until the platform manifest is
regenerated at the v1.4.1 corpus. The engine fixture uses a matching
projection, so the suite is green.

---
id: REQ-155
title: "Compose icon-consumer declarations and gate icons.json / wlogout renders against the corpus"
kind: requirement
status: in-progress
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

- [ ] `TestAssetsSchemaContract` + `TestVerifyAssetsSchemaWindow` green.
- [ ] `make gates-pin` green (`assets=v1.4.1`, `platform=v1.8.1`).
- [ ] new role/gate tests green (compose, validation negatives, projection
      positive/negative, wlogout missing file, idempotent role run).
- [ ] `TestVerifyVars`, `test_pin_audit`, `make release-preflight` pass.
- [ ] full `make test` green.
- [ ] Annotated PATCH tag `v0.1.122`; engine pin values reported for the
      composition (`installer.pin: v0.1.122`, platform `v1.8.1`, assets
      `v1.4.1`).

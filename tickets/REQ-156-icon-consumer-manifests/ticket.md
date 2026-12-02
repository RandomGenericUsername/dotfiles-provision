---
id: REQ-156
title: "Compose and validate the per-consumer icon manifests; derive the bench projection"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
  design: dotfiles-v3/docs/118-icon-consumer-manifest.md §4
worktree: .worktrees/REQ-156/
branch: ticket/REQ-156-icon-consumer-manifests
---

# Compose and validate the per-consumer icon manifests

Doc 118 replaces the tool-side `icon-consumers.yaml` declaration with one
authored `icon-consumer.yaml` per consumer. The manifest owns structure (slots,
panels, icon bindings) and the names of code functions; the app owns the code.
Provisioning must validate the manifests and expose a derived projection for
the bench.

## Requirement

1. `icon_consumers` reads `icon-consumer.yaml` from every installed app tag
   (`<install>/apps/<installDir>/<tag>/`) and `consumer-registry.json` when
   present. A legacy `icon-consumers.yaml` at the tag root is ignored with a
   notice (migrate to the singular manifest).
2. `manifests_dir/icon-consumers.yaml` is the non-AGS manifest source: a
   version-1 list of manifest documents, each with `id` and optional `scripts`
   (`{id, group, variant}`), and no slots/panels.
3. The role emits `<install>/icon-consumers/<id>.yaml` as the validated
   manifest verbatim plus derived `groups` and `surfaces` lists.
4. Validation fails the provision, naming the consumer/id/group/surface:
   manifest shape (version, id, unique ids, exactly one of state/variant,
   trigger/parent resolution, element catalog, unknown keys), every slot/script
   group in the corpus, every surface served, styles/variants declared, and
   every state/value/condition/action name in the app registry. An app that
   uses a named function without a registry fails and names the app.
5. `verify` derives the consumer-id set from the installed units + the
   composition file (no hand list), asserts the projection directory is exactly
   that set, and re-validates each file. The projection/wlogout/vendored
   manifest gates stay.
6. Bump the engine assets mirror and fixtures to dotfiles-assets `v1.5.0`
   (27 groups / 111 rows; family corpus, no ink pins).

## Acceptance

- [x] `icon_rules.py` composes/validates manifests and the projection.
- [x] Role + verify wiring updated; playbook order unchanged.
- [x] Fixtures cover the manifest shape, registry seam and every negative.
- [x] Targeted tests, `make gates-pin`, `make release-preflight TAG=v0.1.124`.
- [x] Full `make test` green.
- [x] Annotated `v0.1.124`; composition pins reported.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.8.2,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.124 (on main) -> PASS (12 checks)
make test -> 1159 passed, 35 skipped, 90 deselected in 3065.22s (0:51:05)
  EXIT=0
pytest test_icon_consumers_role -> 38 passed
pytest test_verify_role (Vars + AssetsSchemaWindow + Playbook) -> 58 passed
pytest test_assets_role (Vars + SchemaContract) -> 19 passed
pytest test_bootstrap_playbook + test_composition_seam + test_pin_audit +
       test_display_manager_role -> 52 passed, 6 skipped
make test-fast -> 613 passed, 11 skipped, 660 deselected
git tag -n1 v0.1.124 ->
  v0.1.124  dotfiles-provision v0.1.124: compose and validate the per-consumer icon manifests
tag object a73b1b095f8a94568ae1fcac59b825325ca97120 ->
  commit 49cb7ac1af27917932a20f345b8fce32e2ca7e64
```

Composition pin values for the mechanical bump (reported, not edited here):

```text
dotfiles/provisioning/installer.pin: v0.1.124
dotfiles/provisioning/program-tuple.yaml: ags-platform v1.8.2,
  dotfiles-assets v1.5.0, contracts v0.14.0
dotfiles/provisioning/assets.yaml: tag v1.5.0
dotfiles/provisioning/apps.yaml: bar v0.7.1, notifications v0.5.3,
  capture v0.7.4, clipboard v0.7.5, wallpaper-selector v0.6.30,
  icme v0.16.0, btop-theme-studio v0.5.2
dotfiles/provisioning/icon-consumers.yaml: must become the version-1
  `consumers:` manifest list (wlogout scripts)
```

Observed migration caveat: the released AGS app tags still ship the retired
`icon-consumers.yaml`, not the singular `icon-consumer.yaml`. The engine now
ignores the legacy file with a notice, so a real provision composes only
`wlogout` until each app releases its manifest. The fixture app manifests prove
the new path.

Observed platform caveat: `ags-platform v1.8.2` still vendors the
`dotfiles-assets v1.4.1` `icons.json`, so the projection gate fails a real
provision of the v1.8.2 + v1.5.0 tuple until a platform release re-vendors the
v1.5.0 projection. The engine fixture uses a matching projection, so the suite
is green.

---
id: REQ-156
title: "Compose and validate the per-consumer icon manifests; derive the bench projection"
kind: requirement
status: in-progress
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

- [ ] `icon_rules.py` composes/validates manifests and the projection.
- [ ] Role + verify wiring updated; playbook order unchanged.
- [ ] Fixtures cover the manifest shape, registry seam and every negative.
- [ ] Targeted tests, `make gates-pin`, `make release-preflight TAG=v0.1.124`.
- [ ] Full `make test` green.
- [ ] Annotated `v0.1.124`; composition pins reported.

---
id: REQ-162
title: "Accept and project the optional slot `spot` field"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
  design: dotfiles-v3/docs/118-icon-consumer-manifest.md §4
worktree: .worktrees/REQ-162/
branch: ticket/REQ-162-slot-spot
---

# Accept and project the optional slot `spot` field

The consumer manifest gains an optional `spot` field on slots: slots sharing a
value are modes of one visual place, so the UI groups them. The engine must
accept/validate it and carry it through the projection.

## Requirement

1. `icon_rules.py` accepts `spot` as an optional non-empty string on a slot;
   other types/empty fail naming the consumer/slot. The projection (YAML + JSON)
   keeps it.
2. Tests: `spot: network` on two slots composes/validates; an empty/non-string
   spot fails naming the consumer/slot; the projected YAML/JSON carries it.
3. Targeted icon-consumers/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.130`; tag `v0.1.130`.

## Acceptance

- [x] `spot` validated and projected in both serialisations.
- [x] Negative tests name the consumer/slot.
- [x] Targeted tests + gates green; `v0.1.130` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.1,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.130 (on main) -> PASS (12 checks)
pytest test_icon_consumers_role -> 45 passed
pytest test_verify_role (Vars + Playbook) -> 51 passed
git tag -n1 v0.1.130 ->
  v0.1.130  dotfiles-provision v0.1.130: accept and project the slot spot field
tag object 5180dee160b67ac174e437b01234ef9ee8de6149 ->
  commit cab40d20d80b195880b73a7fcd4616c43e2976d8
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.130`.
Platform/assets mirrors unchanged at `v1.9.1` / `v1.5.0`.

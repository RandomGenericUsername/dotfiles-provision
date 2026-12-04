---
id: REQ-162
title: "Accept and project the optional slot `spot` field"
kind: requirement
status: in-progress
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

- [ ] `spot` validated and projected in both serialisations.
- [ ] Negative tests name the consumer/slot.
- [ ] Targeted tests + gates green; `v0.1.130` tagged.

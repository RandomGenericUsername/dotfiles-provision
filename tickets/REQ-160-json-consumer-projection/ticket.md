---
id: REQ-160
title: "Emit the JSON consumer projection for the live-apply loop"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
  design: dotfiles-v3/docs/118-icon-consumer-manifest.md §4
worktree: .worktrees/REQ-160/
branch: ticket/REQ-160-json-consumer-projection
---

# Emit the JSON consumer projection for the live-apply loop

The `icon_consumers` role already composes/validates
`<install>/icon-consumers/<id>.yaml` from the installed app manifests. The apps
parse JSON, so provisioning must emit the same validated manifest as
`<id>.json` beside the human YAML. Provisioning recomposes both from the tags;
a bench-written JSON is reverted on the next provision (repo-authoritative, like
the corpus mirror).

## Requirement

1. `compose` writes `<id>.json` from the same projection document as the YAML:
   stable key order, indent 2 + trailing newline, including `scripts`.
2. `verify` asserts every consumer has both files, that the JSON parses to the
   same document as the YAML (which is validated against the installed tag),
   and that the directory set is still exactly the derived consumers.
3. Tests cover JSON emission/equality, missing/invalid JSON, a stale
   bench-written JSON overwritten by compose, and the set check.
4. Targeted role/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.128`, full `make test`; tag `v0.1.128`.

## Acceptance

- [ ] YAML + JSON projections emitted and equal.
- [ ] Missing/invalid/divergent JSON fails verify; stale JSON is overwritten.
- [ ] Targeted + full suite green; `v0.1.128` tagged.

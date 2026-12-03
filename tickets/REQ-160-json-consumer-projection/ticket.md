---
id: REQ-160
title: "Emit the JSON consumer projection for the live-apply loop"
kind: requirement
status: done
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

- [x] YAML + JSON projections emitted and equal.
- [x] Missing/invalid/divergent JSON fails verify; stale JSON is overwritten.
- [x] Targeted + full suite green; `v0.1.128` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.0,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.128 (on main) -> PASS (12 checks)
pytest test_icon_consumers_role -> 43 passed
pytest test_bootstrap_playbook -> 7 passed (icon-consumers before verify)
make test -> 1203 passed, 3 skipped, 90 deselected in 3434.40s (0:57:14)
  EXIT=0
git tag -n1 v0.1.128 ->
  v0.1.128  dotfiles-provision v0.1.128: emit the JSON consumer projection
tag object 9644c947fbff2347ad9bc5540aeeff7bbabef444 ->
  commit 49c6d558accb22b41403d77900f23ea70d047a0c
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.128`.
Platform/assets mirrors unchanged at `v1.9.0` / `v1.5.0`.

# `fix_besiege` handoff and merge record — 2026-12-12

## Purpose

This document records what the `fix_besiege` branch contains before it is merged into local `master`, what is ready to test, what remains incomplete, and which unimplemented troop thresholds were deliberately removed after review.

## Branch state

- The branch was eight commits ahead of `master`; `master` was zero commits ahead and matched `origin/master` at review time.
- The `master` worktree has unrelated local edits in `docs/updates/nexus/1.0.3.1/changelog.md` and a deletion of `docs/updates/nexus/unreleased/changelog.md`. Preserve these edits through the merge.
- The `fix_besiege` worktree had uncommitted source/document/test changes. The modified generated `ids/` files showed only line-ending changes and are not intended feature changes.
- Local `.bak` files and the `build_blunt_test/` export folder are worktree artifacts; do not merge them as source. Preserve them until the worktree-removal step has been explicitly reached.

## Work included in branch commits

1. Removed the automatic siege assault start from the old progress trigger and retained the player distance warning/lift behavior in a dedicated distance-only trigger.
2. Added an initial player strength comparison at siege start. This comparison was later removed locally after review because the player should be allowed to begin a siege regardless of relative strength. Keep the existing menu prerequisite of more than five fit troops where it already applies.
3. Added an AI siege strength comparison. This remains in the branch; it compares cached party/center strength and retains the center strength cap.
4. Added a 1.5 multiplier to center daily food consumption when `slot_center_blockaded == 1`. No gameplay flow currently sets that slot, so the multiplier does not activate in ordinary play.
5. Added three defender-upgrade slots, costs, intended build-day values, and descriptions for armory, provision storehouse, and reinforced defenses. Their menu integration and gameplay effects are not implemented.
6. Updated stale KCT restoration and map-performance tests.
7. Added blunt-weapon battle-casualty handling and its regression test.

## Local changes to include in merge

- **Retain:** removal of the player-vs-garrison power gate from the two normal siege-start actions in `mnu_castle_outside.py`.
- **Retain:** the cleaned concise repository instructions, the tested `compile-review.ps1` helper, the static siege invariant tests (after removing assertions for the discarded troop thresholds), and this handoff documentation.
- **Do not include:** line-ending-only changes in generated `ids/` files; backup files; or exported `.txt` files under `build_blunt_test/`.

## New troop-count proposals deliberately not implemented

The following ideas were proposed but removed from runtime code because their initial menu presentation did not follow Warband's menu conventions and the cheat-mode acceptance flow was wrong/inadequately reviewed:

- Require 10 troops before building ladders.
- Require 50 troops before building a siege tower.
- Let cheat mode bypass those requirements while keeping a clear, usable accept/build option.
- Require AI lords to have at least 50 troops before assigning a new siege mission.

Before implementation, design the menu behavior first: show the requirement in the action's context, keep acceptance visible and usable in cheat mode, and avoid presenting an error as a fake selectable action. For AI, enforce the minimum at the target/mission assignment decision and verify that an undersized lord does not retain or repeatedly retry an invalid order. These are proposals, not current features.

## Current in-game test status

- The 1.5 food multiplier is not ordinarily triggerable until the blockade state has a real gameplay owner/lifecycle.
- Defender upgrades cannot yet be bought or observed in battle.
- Attacker-side preparations (artillery, sanitation, foraging) are design notes only.
- Static checks verify source structure; they do not simulate menu interaction, AI decisions, or a running battle.
- The compile review command completed successfully during the latest source change, exported 31 `.txt` files, and printed `BUILD REVIEW: PASSED`.

## Merge and cleanup scope

Merge `fix_besiege` into local `master` as a fast-forward after committing the intended source, tests, helper, and documentation. Do not push. Preserve the unrelated dirty files in the `master` worktree. Once the merge is verified, remove the `fix_besiege` worktree and branch as requested; do not remove other worktrees or prune stale worktree metadata as part of this cleanup.

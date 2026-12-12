# Repository Instructions

## Required workflow

- Follow `COMMIT_CONVENTION.md` for every commit and create commits through `./tools/git-commit.ps1 commit ...`; this runs the repository commit-message hook.

- Never run `git checkout`, `git revert`, `git reset`, or `git clean` without the user's explicit authorization.
- After every source-code change, run `./compile-review.ps1` from the repository root. Do not claim success unless it prints `BUILD REVIEW: PASSED` and exits 0. If it fails, fix the cause and rerun it.
- Run relevant pytest checks separately. Compilation, static tests, and in-game testing are different kinds of evidence; report each accurately.
- Preserve pre-existing user changes, untracked files, and backups. Never clean them to simplify a build.
- Use `rg` for code searches. If `.codegraph/` exists, follow the CodeGraph instructions before searching/reading code.

## Build command

`compile-review.ps1` runs the project's `compile.bat`, handles its final pause, captures a log, checks every compiler phase and the UI color patcher, verifies process exit status, and confirms exported module `.txt` files changed in the configured `source/module_info.py` output directory. Its log is written to `%TEMP%\warband-compile-review.log` by default. A compile without verified export is a failed review.

## Warband-specific pitfalls

- **Troop slots:** autoloot slots 166–171 overlap the custom armor range 159–176. `set_custom_armor_slots.py` must skip dplmc weapon slots; migration/display/write code handles old negative values. Check all `*_begin`/`*_end` ranges before moving slots.
- **Companion party stacks:** stack 0 is the player. Clickable companion lists should normally start at stack 1 to avoid selecting the player in place of a companion.
- **Presentations:** do not add default margins; the parchment frame already defines the border. For scrollable overlays, keep the final item at Y >= 0; negative Y content is clipped.
- **Runtime bugs:** trace the full trigger/callback path and state gates before editing. After two unsuccessful fixes, add targeted logging and a regression test before asking for another manual test.
# Commit message standard

Use Conventional Commits for every commit: `type(scope): imperative summary` (scope is optional). Allowed types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`, `build`, `ci`, `style`, `revert`. Keep the summary concise and imperative. Git merge commits are allowed. The repository `commit-msg` hook enforces this rule.

Examples:

- `feat(siege): add defender upgrade slots`
- `fix(battle): preserve blunt weapon casualty handling`
- `docs: document siege branch status`

In this clone, the hook is enabled with `core.hooksPath=hooks`. In every clone, agents should create commits through `./tools/git-commit.ps1 commit ...`, which explicitly invokes the repository hook even if that local Git setting is absent.

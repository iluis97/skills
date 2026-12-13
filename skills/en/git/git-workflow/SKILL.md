---
name: git-workflow
description: Organize commits, branches, worktrees, and releases: group changes into commit units, write commit messages, use branches or worktrees, run pre-commit checks, and when needed rewrite history, tag a release, or write a changelog; does not judge release readiness.
disable-model-invocation: true
---

# Git Workflow

## Applicability

- Applies: the working tree has uncommitted changes that must be grouped by purpose; a branch, worktree, or save point must be chosen; local commit history must be organized; a tag, version, or changelog entry is needed.
- Does not apply: changing the code itself, unauthorized push or merge, removing secrets or sensitive data, rewriting shared history without confirmation, or judging release readiness; handle those through the corresponding task or security process.
- Invocation basis: the user explicitly invokes this skill and states whether the task is committing, organizing history, creating a branch, or preparing a release.
- Boundary: by default change only commit organization and version records, not file contents. Show a plan and wait for confirmation before committing. Pushing, force-pushing, and rewriting shared history each require separate explicit authorization.

## 1. Inspect the current state

- Read `git status`, `git diff --staged`, and `git diff` to separate staged, unstaged, and untracked content.
- Read recent commit style with `git log -n 20 --format='%s'`; follow the project's type prefixes, language, scope, and issue-number conventions.
- Check the current branch, upstream, and worktree state so changes are not committed to the wrong branch.
- Independent read-only queries may run in parallel. To inspect an untracked file, run `git add -N` for that file and then `git diff` once instead of reading it repeatedly.

## 2. Identify change units

- Group by purpose, not by file; different hunks in one file may belong to different units.
- One commit equals one independently explainable purpose. Keep an interface with its callers, a field with its migration, and tests with the change they serve in the same unit.
- Mechanical changes such as formatting, renames, and bulk replacements are separate commits. Keep refactoring separate from feature work so each is easier to review, revert, and understand.
- A failing test or reproduction for a defect may be a separate commit adjacent to the fix, ordered fail-then-fix. Do not force a split when no independent case can be written.
- A commit does not have to compile; explain an intermediate state that cannot compile, but do not mix unrelated changes into it.

## 3. Ordering and commit messages

Order by dependency: configuration and schema, core logic, assembly and integration, interfaces and entry points, tests and documentation. Each commit should remain understandable without the later ones.

Commit message format:

```text
<type>(<scope>): <one sentence describing the purpose>

<optional body: reason, key tradeoff, compatibility impact, or operational requirement>
```

- Follow the project's `type` convention; common values are `feat`, `fix`, `refactor`, `test`, `docs`, and `chore`.
- `scope` names the module or feature; omit it when the project does not use scopes.
- The title states the purpose and does not list files. The body adds only information the title does not convey; omit it when there is none.
- Do not claim unverified effects or changes that did not happen. Do not write secrets, internal addresses, or personal information into messages.

## 4. Branches and worktrees

- Keep the main branch releasable by default and use short-lived branches. Follow project naming conventions such as `feature/<short-description>` or `fix/<short-description>`.
- When several tasks run in parallel, use `git worktree add` to give each branch its own directory, avoiding branch switching and interference.
- Prefer a feature flag over a long-lived branch for incomplete work that must merge safely.
- Each successful increment can be a save point, so a failed change can return to the last known-good state.

## 5. Pre-commit checks

- Review exactly what is about to be committed and confirm no out-of-plan changes are included.
- Check for secrets, tokens, local configuration, and tool directories such as `.env`, `*.local`, IDE directories, and agent-client directories. Exclude and flag them rather than committing silently.
- Run the project's tests, lint, and type checks; state honestly which checks were not run. Do not treat "staged" as "verified".
- Follow the project's convention for generated files that belong in version control. Do not hand-edit lockfiles, and review lockfile diffs.
- Report a failed commit or rejected hook honestly; do not bypass the hook.

## 6. Organizing history

Do this only when the user explicitly asks to organize history, and first determine whether the history is shared.

- **Split**: when one commit contains several independently explainable changes, recommit by change unit rather than by file.
- **Squash**: merge only fragments from the same stage, such as WIP, typos, repeated fixes, and commits with a net-zero change. Keep distinct stages of one requirement separate when each can stand alone.
- **Reorder**: arrange commits in dependency order so each remains understandable without later commits. Rebase commits built on the wrong baseline first.
- **Rewrite messages**: explain what changed and why, and preserve attribution such as co-authors.

Safety rails for history changes:

- Create a backup branch and record the pre-rewrite `HEAD^{tree}`. After the rewrite the tree hash must match; if it does not, stop and investigate, and do not push.
- Do not rewrite pushed, merged, or actively shared history without explicit user confirmation; even then, confirm force-push separately.
- Do not change file contents while rewriting history; if the tree hash differs, the rewrite is not complete.
- If a secret is detected, stop history filtering, explain the risk, and give follow-up options.
- Verify in order: content identity, one-to-one correspondence with `git range-diff`, `git show --stat` matching the grouping plan, and honest reporting of author and co-author information.

## 7. Versioning and release

- Use semantic versioning by default: incompatible changes bump major, backward-compatible features bump minor, and backward-compatible fixes bump patch; follow the project's convention when it differs.
- The tag is the source of truth for a release; confirm it points to the accepted revision.
- Write the changelog for users, grouping perceptible changes under Added, Changed, Fixed, and Deprecated rather than repeating commits.
- Releasing, pushing, and force-pushing all require explicit user authorization. This skill does not deploy or publish automatically.

## Delivery

```text
Conclusion: committed / not committed / partially committed / organized / stopped
Commits: <hash> <message>
Grouping basis: the user purpose each group serves
Working tree: clean / remaining uncommitted content
History: unchanged / backed up and organized / tree hash matches
Version: unchanged / tag / changelog change
Remaining: hunks that cannot be separated cleanly, failed or rejected operations
```

- Each commit matches the plan and can be checked with `git show`; inspect the working tree and staging area after committing.
- When push, force-push, or shared-history rewriting is not authorized, the conclusion can only be "not executed" or "stopped", not complete.
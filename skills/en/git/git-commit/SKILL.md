---
name: git-commit
description: Group uncommitted working tree changes into change units and commit them, generating commit messages that follow the project's style to directly produce a clear history.
disable-model-invocation: true
---

# Commit

Starting from uncommitted working tree changes, identify change units, group them, generate messages, and after confirmation commit group by group. The goal is to produce a clear history in one pass, not to tidy it up afterwards.

## Applicability

- Applies: the working tree has uncommitted changes that need to be committed grouped by purpose.
- Does not apply: rewriting existing commit history (use the rewrite history skill), modifying code content, or committing only a single change that needs no grouping.

Evidence is taken in priority order: the user's prompt in this turn, the changes completed in the current session, and the diff between the staging area and the working tree.

## 1. Collect and Verify

- Check `git status`, `git diff --staged`, and `git diff` to distinguish staged from unstaged content; when the user has already given a prompt, verify it against the diff first, and if they disagree, point out the difference before confirming.
- Check the recent commit style with `git log -n 20 --format='%s'`, and follow habits such as type prefixes, language, and issue numbers.
- Independent read-only queries may run in parallel; when the content of untracked files needs to be inspected, run `git add -N` on the target files and then retrieve everything at once with `git diff`, rather than reading file by file repeatedly.

## 2. Identify Change Units

Group by purpose, not by file; different hunks of the same file may belong to different units.

- One commit equals one purpose that can be explained independently; do not split too finely just to inflate the count. Different stages of the same requirement may be split into multiple commits, as long as each can be explained independently, without forcing the whole requirement into one commit.
- Related changes are not split apart: an interface and its callers, or a field and its migration script, should belong to the same commit; mechanical changes (formatting, renaming, bulk replacement) form their own commit; tests and documentation follow the change they serve, or follow the project's conventions when it has different ones.
- A failing test case or reproducible evidence for a defect fix may be split into two adjacent commits ordered failure first, then fix; do not force a split when an independent case cannot be separated. Do not merge forcibly to keep things compilable; an intermediate state that does not compile is a normal trade-off, just state it.

## 3. Order

Dependencies first: configuration and schema → core logic → wiring and integration → interfaces and entry points → tests and documentation. Each commit remains understandable without looking at later commits. When defect fixes are involved, the commit with the failing test case or reproducible evidence comes before the fix; the rest of the dependency order is unchanged.

## 4. Present the Plan and Confirm

For a simple single group, show the full pending commit message directly and briefly describe the included files or hunks; when there is no body, show only one line, e.g. `feat(defence-zone): add defence-zone department authorization`. For multiple groups, use a table listing the sequence number, included files or hunks, full commit message, and dependencies. Do not commit anything before confirmation.

Commit message requirements:

- The title uses `type(scope): description`; scope is required and identifies the module or feature changed in this group. The type is chosen by the purpose of the change, and type and scope naming follow project conventions. The description summarizes the purpose of the change unit in one sentence, without a trailing period.
- The body only supplements necessary reasons, key trade-offs, compatibility impact, or operational requirements not reflected in the title, and is omitted when it adds no new information; when the project explicitly requires a body, keep it per the project convention. The body does not restate the title, itemize files, or expand routine implementation steps; migrations, breaking compatibility impact, and necessary operational requirements must be retained.
- The purpose of each change unit must cover all substantive changes, including configuration, tests, and documentation; do not write unverified effects or changes that did not happen; do not include secrets, internal addresses, or personal information.

## 5. Execute

- For each group, `git add` and then commit; when hunks must be separated, use `git add -p`, and for new files run `git add -N` first. Commit only what is in the plan, without smuggling in out-of-plan changes.
- When secrets, local configuration, and tool directories (`.env`, `*.local`, IDE or agent client directories) are detected, exclude them and notify, never commit silently; when the project explicitly version-controls a directory, follow its convention.
- When a single hunk mixes multiple purposes and cannot be cleanly separated, state the trade-off and let the user decide. When a commit fails or is rejected by a hook, report truthfully and do not bypass the hook.

## 6. Boundaries

- Do not rewrite existing history or force-push; when tidying history, prompt the user to use the rewrite history skill.
- Do not modify code content, only decide which commit a change goes into.
- See [references/commands.md](references/commands.md) for specific commands.

## 7. Delivery

```text
Conclusion: committed / not committed / partially committed
Commit list: <hash> <message>
Grouping basis: each group corresponds to a user purpose
Working tree: clean / retained uncommitted content
Outstanding items: hunks that cannot be cleanly separated, failures, or items awaiting confirmation
```

- Each commit matches the plan and can be verified with `git show`; the working tree and staging area are emptied, and explicitly state when something is intentionally retained.
- When a commit fails or is rejected by a hook, report truthfully and do not bypass the hook.
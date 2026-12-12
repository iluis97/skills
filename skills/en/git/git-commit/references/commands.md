# Grouped commit command reference

Use together with the [main skill](../SKILL.md). Execute group by group according to the plan, not one `git add -A`.

## Inspect and Classify

```bash
# View staged and unstaged separately
git status --short
git diff --staged --stat
git diff --stat

# Full diff of a single file
git diff -- <file>

# Recent commit style
git log -n 20 --format='%s'

# When untracked file content needs inspection: register it, then get the full diff at once, not one `cat` at a time
git add -N <new-file>
git diff -- <new-file>

# When the file is ultimately not committed, unregister it
git restore --staged <new-file>
```

## Group by File

```bash
# Stage only this group's files
git add <file1> <file2>

# Commit
git commit -m "<commit message>"
```

## Group by Hunk (one file belongs to multiple change units)

```bash
# Register new files first so they can be staged by hunk
git add -N <new-file>

# Select hunk by hunk: y stage / n skip / s split into smaller hunks / e edit manually / q quit
git add -p <file>

# Check whether the staged content is exactly the intended part
git diff --staged -- <file>
```

When a single hunk mixes multiple purposes, use `e` to manually remove the lines that do not belong to this group; when it cannot be edited cleanly, decide the trade-off as described in the main skill.

## Undo Accidental Staging

```bash
# Unstage, keeping the working tree changes
git restore --staged <file>

# Unstage everything and regroup
git restore --staged .
```

## Execution Order

Execute group by group in the planned order, and verify immediately after each commit:

```bash
git add <group-files>
git diff --staged --stat          # confirm the scope
git commit -m "<commit message>"
git show --stat HEAD              # review this commit
```

## Omission and Residue Check

```bash
# Should produce no output when all changes have been committed
git status --porcelain

# Verify the history commit by commit
git log --oneline <base>..HEAD
```

## Exclude Sensitive Files

```bash
# First confirm whether it is already tracked
git ls-files -- <path>

# Do not add to the staging area; add to .gitignore if necessary
echo "<pattern>" >> .gitignore
```

A secret that has already entered history requires a dedicated history-filtering tool and is out of scope for this skill.

## Failure Handling

```bash
# Hook failure: fix, re-add, and commit again; do not use --no-verify
git commit -m "<commit message>"

# Commit message written incorrectly and not yet pushed
git commit --amend
```

Rewriting commits that have already been pushed is handed off to the rewrite history skill; this skill does not handle it.

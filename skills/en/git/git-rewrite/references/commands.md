# Commands and Recovery Plan

Use together with the [main skill](../SKILL.md). Complete the backup and tree-hash record before rewriting history.

## Preparation

```bash
# The working tree must be clean
git status --short

# Back up the current branch
git branch backup/$(git branch --show-current)-$(date +%Y%m%d%H%M)

# Record the tree hash before the rewrite
ORIGINAL_TREE=$(git rev-parse HEAD^{tree})
echo $ORIGINAL_TREE

# Confirm only the shared history that affects whether a rewrite is allowed: remote and mainline branches
git remote -v
git branch -r --contains HEAD
```

## Split a Commit

```bash
# Go back one commit, keeping all changes in the staging area
git reset --soft HEAD~1

# Or go back the last 3 commits and reorganize
git reset --soft HEAD~3

# Select hunks to stage (y stage / n skip / s split hunk / e edit manually)
git add -p

# Register new files first, then partially stage
git add -N <new-file>
git add -p <new-file>

# Commit by unit
git commit -m "<first commit message>"
git add -p
git commit -m "<second commit message>"
```

When `add -p` cannot split within a single hunk, use `e` to adjust manually, or commit the whole file first and adjust it in a later commit.

## Merge Multiple Commits

```bash
# Interactive rebase: mark later commits as squash (merge and edit message) or fixup (merge and discard message)
git rebase -i HEAD~5

# Create a fixup commit first, then merge automatically
git commit --fixup=<target-sha>
git rebase -i --autosquash HEAD~5
```

For commit/revert pairs with zero net change: delete both lines in the rebase list; if they have a broad impact, use `git rebase --onto` to skip them.

## Reorder and Change the Base

```bash
# Adjust line order directly in rebase -i; deleting before adding may conflict, so split into two steps if necessary
git rebase -i HEAD~5

# Move the current branch's commits onto a new base
git rebase --onto <new-base> <old-base> <branch>
```

## Rewrite a Commit Message

```bash
# The most recent one
git commit --amend

# A specific one in history
git rebase -i HEAD~5   # change that line to reword
```

## Conflicts and Interruption

```bash
# Continue after resolving the conflict
git add <file>
git rebase --continue

# Abandon this rebase and return to before it started
git rebase --abort
```

When a conflict involves a semantic trade-off, stop and ask; do not mechanically choose "theirs/ours".

## Failure Recovery

```bash
# Return to the backup branch
git reset --hard backup/<branch>-<time>

# Find the state before the rebase
git reflog
git reset --hard HEAD@{<n>}
```

Delete the backup branch only after the user confirms delivery.

## Special Files

```bash
# Rename only by case (case-insensitive file systems such as macOS)
git mv --force <OldName> <NewName>
```

## Secrets

When a secret or credential is found to have entered history, stop the rewrite, explain the risk, and recommend a dedicated history-filtering tool; the secret must also be revoked and rotated. Rewriting history does not equal secure handling.

## Verification

```bash
# Content must be exactly identical to before the rewrite
git rev-parse HEAD^{tree}
git diff backup/<branch>-<time> --stat

# Old and new commit sequences correspond one-to-one; = identical, ! different, and any unpaired commit must be explained
git range-diff backup/<branch>-<time>...HEAD

# Verify commit by commit whether grouping matches the plan
git log --oneline backup/<branch>-<time>..HEAD
git show --stat <commit>

# Authors and co-authors
git log --format='%h %an <%ae> %(trailers)' <base>..HEAD
```

The above side-effect checks need to be run only once after the rewrite; there is no need to repeat them before the rewrite.

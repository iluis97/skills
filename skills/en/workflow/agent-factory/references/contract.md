# Contract and run records

Read by the [skill entry](../SKILL.md) when drafting, confirming, publishing, claiming, or resuming a run.

## Contract template

```markdown
# <Title>

## Goal
<User's desired end result>

## Scope
- Repository: <repository name>
- Baseline: <branch or SHA>
- Affected modules: <module/directory>

## Non-goals
- <What is explicitly not done in this work>

## Acceptance checklist
- [ ] A1 <Observable completion condition>
- [ ] A2 <Build, test, or regression condition>

## Build and verification
- Build: `<command>`
- Verification: `<command or check>`

## Dependencies
- <Issue, service, environment; write "none" if there are none>

## Merge strategy
- Merge automatically after PASS + build/CI passing
- Merge method: squash / merge commit / fast-forward
- Close condition: all acceptance checklist items pass + merge readback succeeds

## Factory
- Run ID: <run id>
- Contract-Version: 1
```

Acceptance items must be numbered `A1`, `A2`, and the Reviewer checks only these numbers and the build commands. Detailed test matrices, boundary cases, and environment notes go in the manifest or run records, not in the issue.

## Issue content

Contains only the contract, not discussion logs, role-play, reasoning processes, or unverified assumptions.

- Title: take the contract's first-level heading; if absent, take the first line of the goal.
- Body: the contract + `## Factory` metadata.
- Labels: default `factory`.
- One issue corresponds to exactly one repository; split cross-repository work into multiple issues/runs.
- `created_at` means the contract was frozen, not that the requirement started; the requirement start time is in the manifest.

## Manifest fields

```json
{
  "version": 1,
  "run_id": "factory-20261212-101500-a1b2",
  "parent_run": null,
  "mode": "intake",
  "status": "draft",
  "requirement": "...",
  "created_at": "...",
  "updated_at": "...",
  "contract": {
    "path": ".../contract.md",
    "version": 1,
    "sha256": "...",
    "confirmed_at": "..."
  },
  "repo": {
    "path": "/abs/repo",
    "name": "repo",
    "base": "main",
    "branch": null,
    "worktree": null
  },
  "issue": null,
  "timeline": {
    "requirement_started_at": "...",
    "plan_confirmed_at": null,
    "issue_created_at": null,
    "started_at": null,
    "verified_at": null,
    "merged_at": null
  },
  "acceptance": [{"id": "A1", "text": "..."}],
  "verdicts": [],
  "merge": {"status": "pending", "sha": null, "readback": null},
  "notes": []
}
```

`contract.sha256` is the actual SHA-256 of the `contract.md` file bytes; `publish` writes the digest into the issue's `## Factory` section. If the issue is edited and the hash no longer matches, treat it as `BLOCKED`.

## Confirmation and versions

- The first `confirm` on `draft` produces v1.
- Before publication, running `confirm --force` again on `confirmed` bumps the version by one and recomputes the hash.
- After publication the contract is frozen; changing the contract requires a new run, not editing the original issue.
- When an issue already exists, `confirm` refuses, to avoid drift between the contract and the published snapshot.

## States

```text
draft → confirmed → published → running → verified → merge_ready → merged → closed
                         ↘ blocked ↗
```

- `draft`: contract draft, waiting to be completed.
- `confirmed`: confirmed by the user, contract frozen.
- `published`: the issue has been created, or an existing issue has been imported.
- `running`: the worktree has been created, and the Builder is executing.
- `verified`: the Reviewer returned PASS; the CI/patch-id/merge checks are not yet complete.
- `merge_ready`: all pre-merge gates have passed, waiting to merge.
- `merged`: merged and readback succeeded.
- `blocked`: insufficient evidence, a contract defect, or an environment or permission blockage.
- `closed`: the issue has been closed and the run has ended.

## Splitting rules

Split only when the following conditions are met:

- Each part has an independent acceptance checklist.
- Each part can be merged independently, and a failure does not damage the other parts.
- Dependencies are clear and can be merged in order.

Do not split for parallelism, file layering, or role division. When cross-repository changes must be merged atomically, create one coordination issue and multiple PRs, merge in dependency order, and do not split the same change into two issues that look independent but must actually land together.

## Timeline

`issue.created_at` is only the contract freeze time. Requirement start, plan confirmation, claiming, start of work, acceptance, and merge are each recorded in the manifest's `timeline`; the original creation time of an existing issue comes from the issue provider, and the claim time is recorded as `claimed_at`.
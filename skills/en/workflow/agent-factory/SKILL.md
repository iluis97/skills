---
name: agent-factory
description: Turn a user requirement into an issue contract, hand it to agent-team in an isolated worktree, verify it independently against the acceptance checklist, and merge after PASS; supports GitHub, GitLab, and local tickets.
disable-model-invocation: true
---

# Agent Factory

Contract and orchestration layer: turn a requirement into an executable contract, publish it as an issue, open an isolated worktree, hand it to `agent-team`, and guard the acceptance and merge gates. Role execution, acceptance methods, and merge details are owned by `agent-team`, `acceptance`, and the merge gate respectively; this skill does not build a parallel set.

## Applicability

- Applies: the user provides a requirement that needs end-to-end delivery and wants to create a ticket, execute in isolation, accept independently, and merge automatically after passing.
- Applies: a GitHub/GitLab issue already exists and must be validated as a contract before being claimed for execution.
- Applies: one requirement spans multiple repositories; each repository is accepted and merged independently.
- Does not apply: pure Q&A, design-only work, or a local change to a single file that needs neither a ticket nor a merge; use the corresponding skill directly.
- Does not apply: the user has not authorized push, merge, or issue creation; obtain authorization first.
- Does not apply: line-by-line manual acceptance is required, or repository policy requires manual merging; use `agent-team` and stop at `merge_ready`.

## Two entry points

- `intake`: the user has no issue. The Lead drafts the contract, the user confirms once, and then the issue is published.
- `claim`: the issue already exists. Validate the contract fields, then claim it; do not reinvent the requirement.
- Use `start` for an issue you created; use `claim` for an existing backlog issue. `claim` is only for existing issues.
- The Lead decides based on complexity whether to decide alone or involve Designer/Builder/Reviewer; discussions go into the decision log, and holding a meeting every time is not mandatory.

## Contract, issue, and manifest

- `contract.md`: the executable contract, containing goal, scope, non-goals, acceptance checklist, build/verification, dependencies, and merge strategy.
- `issue`: the published version after the contract is frozen; `created_at` is the contract freeze time, not the time the requirement started.
- `manifest.json`: the single source of runtime truth, recording the requirement, contract hash, issue, worktree, verdict, patch-id, CI, merge readback, and timeline.
- Default directories: runs under `$AGENT_DATA_HOME/state/agent-factory/runs/`, worktrees under `$AGENT_DATA_HOME/work/agent-factory/worktrees/`, and run logs under `$AGENT_DATA_HOME/logs/agent-factory/`. `FACTORY_HOME` overrides only the run root; `--work-home` and `--log-home` override the worktree and log directories respectively.
- Contract changes go through a new version; once published, the contract is frozen, and changing it requires a new run; before publication, `confirm --force` can bump the version.
- If the issue is edited so the hash no longer matches, report `BLOCKED`; do not silently accept it.
- Record discussions and key trade-offs with `agent-team`'s decision log; this skill does not invent a log format.
- For detailed templates, fields, and splitting rules, see [Contract and run records](references/contract.md).

## Execution

1. `plan` creates the run, contract draft, and manifest; the Lead completes the contract.
2. Show the user a confirmation card: goal, repository/baseline, acceptance checklist, split, merge strategy. Confirmation authorizes creating the issue, pushing, and merging under that contract. After the user confirms, run `confirm`.
3. `publish` creates the issue; use `claim` to import an existing issue.
4. `start` creates an independent worktree and branch for each issue and hands it to `agent-team`.
5. The Builder implements; the Reviewer accepts independently only against the issue's acceptance checklist and build commands, returning `PASS / ISSUES / BLOCKED`.
6. After `PASS`, verify the revision, patch-id, CI, and mergeability, merge through the merge gate, and read back; `ISSUES` returns to the Builder, for at most two rounds; `BLOCKED` goes to the user or Lead.
7. After merging, close the issue and record the verdict, merge SHA, and readback evidence.

Commands and parameters follow `python3 scripts/factory.py --help`; the script handles run directories, contract hash, issue publication, worktrees, and status cards.

## Acceptance and merge

- The Reviewer must not add acceptance items; record checklist gaps as `BLOCKED(contract_gap)` and let the Lead decide whether to change the contract; ask the user again only when the contract change involves a scope change.
- Automatic merge conditions: PASS + evidence for every acceptance item + build/CI passing + patch-id matching the accepted revision + mergeable + merge readback succeeds.
- If branch protection does not allow automatic merge, or a manual review is required, stop at `merge_ready` and do not bypass it.
- Merge only one at a time; if the base moves and the patch-id changes, accept again.
- Merge details follow `agent-team`'s merge gate; this skill does not repeat the rules.

## Multiple repositories and splitting

- By default, one issue and one run.
- Split only when acceptance is independent, merge is independent, and a failure does not affect the other parts.
- One run/issue per repository; link runs for the same requirement with `--parent-run`.
- When cross-repository changes must merge atomically, create a coordination issue plus multiple PRs, merge in dependency order, and do not split them into falsely independent issues.

## Boundaries

- The user appears only once, at contract confirmation; afterward acceptance and merging do not need the user. Security boundaries are the exception: deleting data, secrets/permissions, production releases, out-of-scope modifications, force-push, and similar actions still require explicit user authorization.
- Do not split just for parallelism, do not automatically create issue drafts, and do not build a scheduler, dashboard, or queue.
- Do not modify the rules of `agent-team` or `acceptance`; this skill only invokes them.
- Do not use the issue as a discussion log; discussions go into the decision log.
- Do not PASS without evidence, and do not describe "queued/CI green" as "merged".

## Delivery

```text
Conclusion: merged / pending merge / blocked / not started
Run: ...
Mode: intake / claim
Contract: v... / hash... / confirmed / unconfirmed
Issue: provider #id url (one line per repository)
Worktree: path / branch (one line per repository)
Acceptance: PASS / ISSUES / BLOCKED + evidence
Merge: read back <sha> / merge_ready / blocked
Next step: ...
```
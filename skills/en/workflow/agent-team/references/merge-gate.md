# Merge gate

Read by the [skill entry point](../SKILL.md) when a code delivery needs merging or landing. Use only when the user has explicitly authorized a merge; reading this file does not authorize committing, pushing, merging, or deploying.

## Inputs

- Original goal, acceptance criteria, and allowed review scope.
- An independent Reviewer's `PASS` verdict, validated by `scripts/validate_verdict.py` in the `acceptance` skill package.
- The revision the verdict corresponds to (commit SHA or uncommitted diff range).
- Current head, target branch, and merge method.
- Decision log path (if any).

## Sequence

1. **Confirm independence**: the Reviewer did not write or modify the reviewed code; self-checks, the same executor changing perspective, and session self-reports do not count as an independent verdict.
2. **Validate the verdict**: check `verdict / object / scope / revision / evidence`; PASS has at least one verifiable piece of evidence, and a code verdict must have a revision. Validation failure or an evidence gap is treated as `BLOCKED` and does not proceed to merge.
3. **Check the patch**: after a rebase, retarget, or conflict resolution, compare the patch-id of the verified revision with the current head. Use a SHA for a single commit and a `<base>..<head>` range for multiple commits:
   ```sh
   python3 scripts/patch_id.py compare --verified <verified-rev> --head <head-rev>
   ```
   You can also use git directly:
   ```sh
   git show <verified-rev> | git patch-id --stable
   git show <head-rev> | git patch-id --stable
   ```
   Identical patch-ids only mean the patch content is the same; a moved base, test or configuration changes, and conflict resolution still require rerunning affected checks. A different patch-id counts as a new patch; re-run acceptance and do not reuse the old PASS.
4. **Merge one by one**: start from the bottom of the stack and merge only one at a time; change only the necessary base/retarget. Use force-push only with `--force-with-lease`, and only push your own branch.
5. **Read back after merge**: read the actual state of the target branch or PR and confirm the merge commit contains the verified patch. Being queued, having requested auto-merge, or green CI does not mean done.
6. **Failure handling**: when a merge fails, the target branch changes, or the read-back is inconsistent, return to step 3; do not write "queued" as "merged".

## External Reviewer

When an independent session is needed, explicitly invoke `agent-session` to start an agent that did not participate in the implementation:

- Hand off the original goal, acceptance criteria, revision, allowed scope, and verdict output path.
- Require it to output only `PASS / ISSUES / BLOCKED`, with evidence pointing to a SHA, `file:line`, command result, or artifact.
- Accept only a verdict file or structured result that passes `validate_verdict.py`; a self-report in the session does not count as a verdict.
- When the external agent cannot write files, the Leader transcribes it verbatim into the verdict JSON and then validates it; transcription does not change the content and does not make the transcriber the Reviewer.

At minimum, state clearly in the task:

```text
Goal: <original goal>
Revision: <sha or uncommitted range>
Acceptance criteria: <measurable criteria>
Allowed scope: <runnable checks and readable files>
Forbidden: modify the reviewed object
Output: <path>/verdict.json, fields per validate_verdict.py
```

Use this passage as the `--task` content for `agent-session`, and give it an independent writable output directory.

## Records

The Leader writes the verdict, revision, patch-id result, and merge read-back into the decision log, with actual pointers in the evidence column (SHA, PR, `file:line`, or artifact path), not conclusions such as "checked".
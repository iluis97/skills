---
name: work-log
description: Organize work already performed in the current conversation, merge it by complete requirement, determine time and status, estimate effort, and save a daily Markdown record after user confirmation. Use when recording work from this conversation; not for scanning other projects or sessions, compressing external material, submitting to a timesheet system, or writing a formal report.
---

# Work Log

## Applicability

- Applies: the user asks to summarize or record work from this conversation, or there is recordable work already performed; when the user specifies a requirement, date, or supplementary content, handle only the specified scope.
- Does not apply: no recordable content; needing to scan other projects or read other sessions; compressing external material; needing to submit data to a timesheet system or task platform.
- Summarize only based on the visible conversation, actual operation results, and information provided by the user; do not write discussions, plans, or suggestions as completed items.
- Maintain only the local work log; do not proactively invoke other skills.

## References

- [Time and timesheet rules](references/time-rules.md): start and end times, status determination, and effective-effort estimation.
- [Daily record format](references/format.md): fields, examples, and numbering rules.

## 1. Scope and record basis

- For an incomplete requirement, record the work performed, indicating the current status, results achieved, and what remains. Tests, integration, or deployment not executed must not be written as completed.
- When there is no recordable content, explain why; do not fabricate entries or create an empty daily file.
- By default, do not output test-related content in drafts or formal records, including test development, execution, case counts, pass rates, failure details, and test results replaced by phrasing such as "locally verified"; this applies to titles, status, work content, completion results, and estimation basis.
- Do not output statements about unexecuted items or scope disclaimers, such as "no real-device end-to-end integration testing was performed," "not deployed," or "not released"; do not list follow-up items outside the agreed scope as to-do. Work genuinely remaining within the agreed scope must still be marked as in progress, with a brief description of specific to-dos.
- The exclusions above only affect what the summary displays; they do not change the principle of determining status, start and end times, and effective effort from actual work. Deleting related text does not automatically reduce timesheet hours; change the number only when the user explicitly adjusts the hours or the original estimate was wrong.

## 2. Directory and date

- The directory is selected in order: user-specified directory, `WORK_LOG_DIR`, `$AGENT_DATA_HOME/data/work-log/records/` (default `~/agent-data`; on Windows, `%USERPROFILE%\agent-data\...`). The directory must be expanded to an absolute path; if it is invalid or inaccessible, explain why and ask the user to specify one; do not silently change the location.
- Use the local machine date; file name `yyyy-mm-dd.md`; for backfilling history, use the specified date. The draft fixes the target date; if midnight passes and confirmation still occurs, save to the file already displayed.
- When organizing, read all records for the target date; if the file does not exist, confirm before creating it. By default check only the target date; expand the scope only when the user specifies cross-day or historical records; do not scan all history.
- Records for different projects on the same day go in the same file, with the project noted for each item; use UTF-8 and store the records outside the skill installation directory.

## 3. Requirement merging, time, and timesheet

- By default, one complete business requirement corresponds to one work item, named with specific actions and objects. Plans, development, troubleshooting, rework, verification, and documentation for the same goal are merged into the work content; split only when goals and delivery results are independent and can be accepted separately. Do not split by interfaces, modules, channels, file counts, or conversation turns.
- When merging work items, check the scope, remove overlapping content, and do not double-count hours. Prefer the project name specified by the user, then the determinable current project name; if it cannot be determined, mark "unspecified."
- For detailed rules on start and end times, status determination, and effective effort, read [Time and timesheet rules](references/time-rules.md). Do not leave fields to the user that you can determine yourself.

## 4. Matching existing records

First match by project, requirement goal, recorded work scope, and results, then decide the operation; different titles do not mean different requirements. Different stages of the same requirement are merged by default, and duplicate content within this round's draft must also be merged.

| Operation | Applies when | Saving and hours |
|---|---|---|
| Add | The goal is independent and existing records do not cover it | Add a work item and estimate the work performed this time |
| Supplement | An existing requirement has new progress not yet recorded | Merge into the original number and add only the new effort |
| Revise | Correct the title, content, status, time, or hours | Update the original number; by default do not add hours; when hours are explicitly corrected, list the difference |
| Skip | Covered by existing records with no new progress | Do not write; do not accumulate hours |

- New progress on the same requirement must not create a separate entry just because the title changed or the work was reorganized. Check hours and work content for duplication together; do not count cumulative total hours again as new effort.
- When ownership cannot be determined, show the possibly related original records and clarify; do not add a new entry directly. Distinguish between the user saying "add 1 hour" and "change total hours to 1 hour"; ask when ambiguity affects the result.
- On repeated invocation, continue editing the unsaved draft visible in the current conversation; do not regenerate identical work items, and do not treat the draft as a saved record. When a draft from another session is not visible, ask the user to provide it or reorganize.

## 5. Draft and confirmation

1. Determine the scope, directory, and date, read existing records, and complete ownership matching. Determine time, status, and effective effort from the conversation process first; do not leave fields to the user that you can determine yourself.
2. Show the draft to be saved:
   - At the start, state "The following is a draft to be saved and has not yet been written to a file," and give the target date and absolute file path.
   - The change list must state the operation, work item, change summary, and hours change; for existing records, note the original number, and for skipped items, explain which entry covers them. When there is only a single simple addition, one sentence is enough.
   - Show the full content of each work item. New titles use `1 · requirement name`, `2 · requirement name`; existing items use `Supplement 003 · requirement name` or `Revise 003 · requirement name`. Draft numbers are only for confirmation in this round; do not add process labels such as "temporary item" or "pending confirmation item" to titles; skipped items do not enter the body to be saved.
   - For supplements and revisions, explain the added work and changed fields; for time, status, hours, and similar fields, list the original and new values; when the body is long, summarize the textual changes, then show the full merged content.
   - Separately list the hours of new work items, the added hours for supplements to existing items, the increase or decrease from revised hours, and the total hours change for this round; do not repeatedly accumulate unchanged existing hours. Totals for operations that do not apply may be omitted.
3. Wait for user confirmation; do not write the formal record before confirmation. Ask the user only to check the full draft; do not routinely ask them to re-provide times, statuses, or hours that can be determined from the conversation; when there really is a key gap, state the gap once. When the user explicitly says "save directly after making these changes," make the specified changes and save without asking again.

The first organization still requires showing a draft for user confirmation. Confirmation applies to the content already shown and changes explicitly specified by the user; it does not extend to new requirements not shown.

## 6. Saving and checking

- Before writing, re-read and match existing records, preserving content added by other sessions or the user. When the same requirement has already been written, do not append a new entry; show differences that affect confirmed content first and confirm them; do not overwrite conflicting versions.
- New numbers continue from the largest number of the day, at least three digits (`001`); supplements and revisions keep the original number; a new file writes the date main heading only once.
- New additions only append; supplements or revisions only replace the corresponding entry. Use the tool's conflict detection or exclusive write; when concurrency cannot be guaranteed, avoid operating at the same time; on conflict, stop and re-read.
- After writing, check entries, times, status, hours, and numbers; on failure or uncertainty, explain the status and check whether the write already happened before retrying.
- After successful checking, report the date, file link, changes to each number, and hours change; report "saved" only after confirming the write succeeded.

## 7. Delivery

```text
Conclusion: saved / not saved / partially saved
File: absolute path
Changes: numbers and summaries for additions, supplements, revisions, and skips
Hours: new effort, revision increase or decrease, total change this round
Unconfirmed: write failures, conflicts, or content to be added
```

- Do not report "saved" before confirming the write succeeded.
- Describe drafts and saved records separately.

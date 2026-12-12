# Daily Record Format

This file is read conditionally by [`SKILL.md`](../SKILL.md): use it when generating a draft or a formal record.

Each complete requirement uses a second-level heading. Project, status, start and end times, estimated hours, work content, and completion results are required; "Estimation basis" is used for complex requirements; when the time can only be determined approximately, add a sentence for "Time basis"; "To complete" is filled in only when work remains. Drafts use display numbers; formal numbers are assigned when saving. The date heading indicates the record date, and the start and end times indicate actual work time and may cross days; date precision is itself valid time, not missing data.

```markdown
# Work Summary · 2026-11-18

## 001 · Fix duplicate submission on the login form

- Project: Admin console
- Status: Completed
- Start time: 2026-11-18 09:30
- End time: 2026-11-18 10:00
- Estimated hours: 0.5 hours

### Work content

- Add button disabling during submission.

### Completion result

Requests are not sent repeatedly during submission, and the user can resubmit after a failure.

## 002 · Develop the device onboarding feature

- Project: Device management platform
- Status: In progress
- Start time: 2026-11-17
- End time: Not yet ended
- Estimated hours: 3 hours
- Estimation basis: Includes protocol review, message parsing, and device status onboarding.

### Work content

- Review message fields and implement parsing.
- Connect device status and spectrum data.

### Completion result

Completed the message parsing logic.

### To complete

- Complete the agreed device configuration feature.
```
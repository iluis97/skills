---
name: release-readiness
description: Check release readiness across code quality, security, performance, accessibility, infrastructure, documentation, monitoring, staged rollout, rollback, and post-launch verification. Use before a launch, canary, or production release; not for actually deploying, replacing independent acceptance, or modifying code; use `git-workflow` for version operations, tags, and changelogs.
---

# Release Readiness

## Applicability

- Applies: a first launch, a significant change, a data or infrastructure migration, a canary or beta, or when a pre-launch checklist or rollback plan is needed.
- Does not apply: actually deploying, pushing, merging, or force-pushing; replacing independent acceptance, modifying code, filling in a design proposal, or read-only investigation; version operations, tags, and changelogs; handle those through the corresponding task or authorization process.
- Invocation basis: the user asks to prepare a release or check launch conditions, or the task reaches the pre-release stage.
- Boundary: perform only pre-release checks and judgment; do not deploy, release, push, or change data. When execution is needed, the user authorizes it explicitly and hands it to the corresponding executor.

## Pre-launch checks

### Code and tests

- Unit, integration, and end-to-end tests pass for the actual scope; build, lint, and type checks have no new errors.
- Code review is complete, with no blocking TODOs, debug output, or known unfixed defects.
- Error paths, timeouts, retries, fallbacks, and resource release are handled explicitly.

### Security

- Code, configuration, and logs contain no secrets, tokens, or full personal information.
- User input is validated at boundaries; authentication, authorization, injection protection, output encoding, and CORS are configured as the project requires.
- Dependencies have no known high-severity vulnerabilities; new dependencies have grounds in maintenance status, size, and license.

### Performance and accessibility

- Critical paths have a comparable baseline, with no new N+1 queries, unbounded loops, or unpaginated lists.
- UI changes are checked for keyboard operation, focus, contrast, and error messages; run accessibility checks when needed.
- Frontend changes are checked for load, interaction, and layout-stability metrics; do not claim a performance improvement without measurement.

### Infrastructure and documentation

- Production environment variables, database migrations, DNS, certificates, health checks, and log collection are ready.
- Monitoring, error reporting, and alerting are configured and can answer "is this release healthy".
- README, API documentation, changelog, and operational instructions are updated; migration and rollback steps can be executed by a successor.

## Feature flags and staged rollout

- Prefer a feature flag for incomplete or high-risk work; every flag has an owner, default, expiration date, and cleanup plan.
- Test both flag states; do not nest flags and create a combinatorial explosion.
- Rollout order: verify in staging, deploy to production with the flag off, enable for internal users, then 5% of traffic, 25%, 50%, and 100%. At each stage observe error rate, latency, and business metrics before advancing, holding, or rolling back.
- Set advance thresholds from the project baseline; roll back immediately if error rate or latency is clearly above baseline, data integrity is affected, or a security issue appears.

## Rollback plan

- State trigger conditions, rollback steps, handling of database or data migrations, expected rollback time, and who to notify.
- Prefer disabling a feature flag; when reverting a version, confirm the target revision and tag, then re-check health and error rate after the rollback.
- Every data migration needs a corresponding rollback or recovery path; when rollback is impossible, state the recovery approach and risk.
- Confirm before release that the rollback steps are executable; an unverified rollback plan is not ready.

## Monitoring and post-launch verification

- In the first hour after release, check health checks, error rate, latency, key business metrics, logs, and critical user flows.
- Monitor symptoms users feel, not only cause metrics such as CPU and memory; alerts should be actionable and link to a response procedure.
- After release, confirm that feature flag state, version tag, and the actual running revision agree; stop and investigate when they do not.
- Record actual observations, uncovered scenarios, and remaining risk; a release does not mean every problem has been verified.

## Delivery

```text
Conclusion: ready / ready with conditions / not ready / blocked
Scope: release object, environment, and revision
Checks: actual result and evidence for each check
Risks: unmet items, known limitations, and impact
Rollout: flags, stages, and advance/rollback conditions
Rollback: trigger conditions, steps, and expected time
Post-launch: metrics, observation window, and owner
```

- List unmet items separately; unconfirmed is not passing, and "it should be fine" is not evidence.
- When deployment, release, push, or data change is not authorized, the conclusion stops at "ready" or "blocked"; do not claim the release is live.
# Decision log

Read by the [skill entry point](../SKILL.md) for medium-to-large, multi-executor, or cross-session tasks. Small tasks can be inline and do not require a separate log.

## Usage

```sh
python3 scripts/decision_log.py start --path .audit/<task>.tsv
python3 scripts/decision_log.py append --path .audit/<task>.tsv \
  --phase design --decision "choose incremental migration" --why "preserve rollback" \
  --evidence "design.md:42" --result chosen
python3 scripts/decision_log.py check --path .audit/<task>.tsv
```

## Records

- The file is an append-only TSV with columns `ts / phase / decision / why / evidence / result`.
- `start` writes the starting row for a run; the returned `run:` identifier distinguishes parallel or resumed sessions.
- `append` records decisions, checkpoints, and rework reasons, not every tool call.
- `evidence` holds a verifiable pointer, such as a commit SHA, `file:line`, a command result, or an artifact path.
- History is never edited; correct errors with a new superseding row. `check` validates the header, column count, timestamps, and empty fields.

## Use

- The Leader is responsible for writing; the Reviewer reads key decisions and evidence when a log exists, but the log does not replace actual checks.
- The decision log is not an acceptance verdict and does not prove task completion; conclusions still follow `acceptance`'s `PASS / ISSUES / BLOCKED`.
- Provide the log path on delivery; when there is no log, explain the recording method.
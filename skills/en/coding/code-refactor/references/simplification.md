# Simplification Guide

## Five principles

1. **Preserve behavior exactly**: keep inputs, outputs, side effects, errors, and edge cases identical; when unsure, do not change it.
2. **Follow project conventions**: read the project standards and neighboring implementations first. Simplification is not imposing personal preferences on the codebase.
3. **Prefer clarity over cleverness**: compact code that requires a mental pause is worse than a direct, readable version.
4. **Maintain balance**: do not inline a helper that gives a concept a name, merge unrelated logic into one large function, or sacrifice readability for fewer lines.
5. **Scope to the current change**: simplify recently modified code by default; refactoring unrelated files is a separate task.

## Understand before touching

Before changing anything, answer: what does this code own, who calls it, what does it call, which edge and error paths exist, and why might it have been written this way? Read callers, tests, and history when it is unclear. This is Chesterton's Fence: understand why the fence is there before deciding whether to remove it.

## Common opportunities

| Pattern | Signal | Simplification |
|---|---|---|
| Deep nesting | Three or more levels are hard to follow | Use guard clauses or extract a predicate |
| Long function | One function has several responsibilities | Split into focused, well-named functions |
| Nested ternaries | The reader must hold several branches in mind | Use if/else, switch, or a lookup table |
| Boolean parameters | `doThing(true, false, true)` | Use an options object or separate functions |
| Generic names | `data`, `result`, `temp`, `item` | Rename to describe the content |
| Duplicated logic | The same lines appear in several places | Extract a shared function after confirming the semantics match |
| Dead code | Unreachable branches, unused variables, commented-out code | Confirm there are no references, then remove |
| Abstraction without value | A pass-through wrapper or a factory with one strategy | Inline or remove it; keep genuinely necessary extension points |

## Verify in small steps

- Make one simplification at a time and run the relevant tests immediately; revert and reconsider if they fail.
- Do not batch several simplifications into one change that is hard to attribute.
- If a simplification requires changing tests to pass, suspect that behavior changed first.
- For a large scope, prefer automated rewrites or split the work into several reviewable changes.

## Completion checks

- Existing tests pass without modification, and the build and static checks have no new warnings.
- Error handling was not removed or weakened, and no dead code was left behind.
- The diff is clean and contains no unrelated changes.
- The result follows project conventions and is easier for a new team member to read; if it is harder, revert.
# Design and implementation rules

This file is read conditionally by [`SKILL.md`](../SKILL.md): use it when accepting a proposal handoff, or when changes involve structural, contract, or behavioral risk; consult the corresponding sections for comments, logging, and formatting as needed.

## Proposal handoff

When accepting an existing proposal, obtain the valid goal, acceptance criteria, write boundaries, project conventions, and existing modifications together. Decide local implementation choices within the proposal yourself; when you find contradictions, infeasibility, or a need to change the core model, interfaces, key behavior, established technology tradeoffs, or authorization scope, explain the basis and impact to the requester, and do not redesign or lower standards on your own. Return the actual changes, self-check evidence, proposal deviations, and remaining problems.

## Design and implementation

- Prefer reusing the project's existing types, interfaces, components, and extension mechanisms; implement within the established architecture and do not adjust the architecture on your own.
- Expand control flow according to business semantics: preconditions, legitimate no-ops, and failure branches may exit early; clear parallel business branches keep `if/else` and are not forcibly split into scattered early returns; boolean results are expressed directly.
- When complex business logic has genuine multiple variants, multiple reasons for change, or clear collaboration relationships, and direct implementation would duplicate branches, create coupling, or require repeated changes, use design patterns, and compose multiple patterns by responsibility. Before composing, confirm that each pattern corresponds to an independent responsibility or reason for change, and that call direction and data flow can be explained in one sentence; after composition it must still satisfy KISS and SOLID, and pattern structures that do not eliminate real branches, duplication, or coupling are not introduced.
- Accept pattern structures with KISS and SOLID: each pattern role corresponds to one responsibility or reason for change, replacement does not change caller contracts, interfaces are split by real consumers, and dependencies point to stable abstractions already in the project; when any is unsatisfied, first simplify or merge responsibilities, and never judge design depth by the number of patterns.
- When adding or adjusting data shapes, define the core data structures, state, ownership, and interfaces first, then write the business flow; before crossing modules, define the invocation pattern and error contract first.
- A new requirement must not be handled with only a local patch: when the existing model cannot naturally accommodate it, reintegrate data shapes, interfaces, and flows as if "the requirement had existed from day one", migrate callers in the same batch, and keep no temporary dual paths. Redesign requires proposal grounds, measurement evidence, or explicit authorization; minimal sufficient changes do not proactively rewrite.
- For feature implementation or structural changes without precedent where the choice affects structure, first compare two or three candidate data shapes or interface boundaries at the lowest cost, and delete experimental code after choosing.
- When evolving an existing implementation, subtract first: within the authorized scope, delete unreferenced code, invalid validation, and placeholders, then add on the simpler baseline; do not expand or shrink the goal for this.
- Test structure by reader burden: can a new reader answer "where does X come from, what can change X" without tracing layer by layer? If not, prefer merging wrappers that only forward once, narrowing the scope of mutable state, or eliminating hidden state that requires synchronization in multiple places.

## Validation, state, and data

- New entry points and new trust boundaries keep necessary checks; when trimming validation, preserve permissions, business state that may change, write scope, concurrency, and consistency safeguards.
- For fixed business values, prefer reusing existing constants, enums, configuration, or type capabilities; when no suitable definition exists, name them within their scope. Do not turn fixed business definitions that have no actual need to vary into configuration items, do not modify published state or type codes on your own, and semantically clear local literals need not be extracted. Straightforward code with a clear shape that is local and not expected to grow in the short term need not be forced into a model.
- When the same entity has multiple phase markers that must be synchronized, or branches that keep growing by type or channel, prefer expressing them centrally with enums, state machines, tables, or polymorphism; the criterion is reducing branches and illegal states.
- Collection handling: use loops for complex branches, side effects, or early termination; without business grounds, do not treat zero values as missing values, and handle duplicate keys and conflicts according to the business definition.
- Batch access should be completed in batches, with batches, transaction scope, and partial failure handling made explicit.

## Exceptions, transactions, concurrency, and resources

- Catch exceptions for grounded recovery, supplemental diagnostic context, or translating exception semantics; in other cases, hand them to the unified exception mechanism, and preserve the cause chain when translating.
- Separate external calls, cache modifications, and message sends from local transaction boundaries: define transactions by business atomicity, do not put unrelated external calls in long transactions, and do not mistake a local transaction rollback for external side effects or cache having been automatically undone.
- When maintaining a cache after a database write, prefer reusing post-commit callbacks to prevent residues after rollback.
- For concurrency conflicts, prefer eliminating shared state, narrowing scope, or separating ownership before considering locks; retries and message redelivery must make idempotency keys, terminal states, and side-effect semantics explicit.
- Release resources created and owned by this layer on normal, exceptional, early-return, and cancellation paths; do not close shared resources that are borrowed or managed by a container on your own.

### Prohibitions

- **Mechanical splitting and responsibility-free forwarding**: never split complete logic into small methods that lack independent semantics, reuse value, or readability benefit, and never add wrapper layers without independent responsibility.
- **Wrong merging and broken coherence**: never forcibly merge implementations with different business rules or different reasons for change, or introduce formalized decoupling that only adds indirection without improving responsibilities.
- **Ungrounded abstraction**: never add interfaces, base classes, strategies, factories, or configuration layers based only on a single implementation or assumed future extension; except structures explicitly required by a proposal, contract, or measurement evidence, extension points unrelated to the goal added under the task still fall into this category. Pattern structures supported by genuine multiple variants, collaboration relationships, or proposal requirements in complex business logic do not fall into this category, but the number of patterns must still match responsibilities and readability.
- **Pattern stacking and demonstrative design**: never lay out factories, strategies, or chains of responsibility for a single implementation, never stack pattern combinations that only add indirection and intermediate layers within the same responsibility boundary, and never introduce patterns unrelated to business variants or treat the number of patterns as design depth.
- **Duplicate validation and ungrounded defense**: never re-judge or re-validate conditions, parameters, dependencies, or non-null returns already guaranteed upstream on the same path and still valid, and never add layer-by-layer null checks and fallbacks lacking input source or business rule grounds.
- **Swallowing exceptions and disguising failure as success**: never continue execution after an empty catch, after catching without either recovering or propagating per contract, or convert a real failure into an empty collection, null value, default object, zero value, successful return, or skipped exceptional data (except where the contract explicitly allows).
- **Type escape and silent failure**: never bypass checks with casts, ignored compiler warnings, or dynamic typing; never replace a business failure that should be reported with an early exit that produces no result, except for no-ops the contract allows.
- **Business values, codes, and conflicts**: never use unnamed business status codes, type codes, or thresholds directly in conditions, assignments, and computations, never redeclare constants or enums already in the project with the same semantics, never map unknown codes to normal states without contract grounds, and never arbitrarily retain or merge duplicate data when no business policy exists.

## Comments, logging, and formatting

Comment language follows project conventions; languages that support imports reference types through imports. See [Java coding rules](java.md#javadoc) for the scope and placement requirements of Javadoc for Java classes, interfaces, methods (including private methods), and constructors.

- Business branches added or modified in this change must have a comment close to the implementation explaining the business scenario, handling intent, or reason, corresponding to each branch rather than merely translating the condition expression or vaguely describing the whole conditional structure; simple conditions or clear naming are not grounds for omission.
- Basic technical guards for pure NPEs, out-of-bounds, etc. may be exempt; when a null or boundary check also carries business meaning, it still requires a comment.
- Business fields, configuration parameters, business constants, and enum items added or semantically changed in this change should provide or retain accurate business comments; add explanations when units, code sources, value constraints, null values, or defaults are involved.
- When existing types or enums centrally define the full meaning, prefer referencing them; annotate raw code fields with their defining source; local variables need not be commented one by one.
- Comment requirements are limited to the scope of this change; do not batch-rewrite unrelated code to fill in comments; handle generated code per project conventions.
- Adjusting comments immediately adjacent to this change to keep comments consistent with the implementation (e.g. deleting an item and reordering numbers) is within the change scope.

### Logging

- Logging must not change business behavior or outcomes, nor significantly slow normal processing: do not add business branches, and do not change control flow, return values, transaction boundaries, or data processing results.
- Log with parameters, check the log level before serialization or heavyweight computation, and sample or make asynchronous as needed on high-frequency or performance-sensitive paths.
- Log key business changes, external failures, and context needed for diagnosis; use a unified, searchable keyword prefix for the same business flow and retain key business identifiers and processing steps or outcomes.
- Clarify logging responsibilities along the call chain: the current layer records the exception with its stack trace when responsible, does not log the same exception repeatedly, and does not treat logging as a substitute for recovering from an exception or continuing the normal flow.

### Prohibitions

- **Duplicate comments**: never merely translate variable names, restate assignment statements, or translate simple code line by line.
- **False and stale descriptions**: never invent authors, dates, performance guarantees, or capabilities not yet implemented, and never retain comments or documentation inconsistent with the current implementation.
- **Abusing fully qualified type names**: in languages that support imports, never write fully qualified type names at usage sites when there is no name conflict or ambiguity.
- **Log leakage**: never output credentials, tokens, or complete sensitive objects in logs.

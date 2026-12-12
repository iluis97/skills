# Proposal delivery and revision

Read by the [skill entry](../SKILL.md) when organizing, handing off, and revising a proposal.

## Organizing a proposal

The following is content reference; choose, merge, or expand according to the task, and not every section is required every time:

| Content | Question to answer |
|---|---|
| Summary | What is the recommended approach, and what are the core changes and main costs? |
| Goals and boundaries | What problem does it solve, what are the completion conditions, and what may change? |
| Current state and grounds | What are the current entry points, call chains, data, and limitations, and where is the evidence? |
| Key decisions | What real candidates exist, why is this one recommended, and which premises are unverified? |
| Detailed design | How do data, responsibilities, interfaces, state, and flows collaborate, and how are boundaries and failures handled? |
| Impact and evolution | Which callers, configuration, data, and documentation are linked, and how are compatibility, switching, and recovery handled? |
| Implementation plan | Where do change units land, what are the dependencies, and what implementation freedom is allowed? |
| Validation plan | How is each completion condition observed, what evidence is needed, and what situations do not count as complete? |
| Open items | What do gaps affect, who provides decisions, or what experiment removes uncertainty? |

Small tasks may be covered in a few paragraphs. Complex tasks may use goal identifiers to link design, implementation, and checks; pseudocode, state diagrams, or sequence diagrams are used to remove concrete ambiguity, not to pile up diagrams unrelated to decisions.

Current-state facts cite actually read files, symbols, documentation locations, or runtime evidence. Clearly distinguish "existing", "proposed", and "to be verified", and do not write unverified paths, dependency capabilities, or performance data as facts.

## Implementation and validation handoff

- Concrete changes should let implementers locate entry points and impact scope; key business rules, interface contracts, and data ownership are not left for implementers to guess.
- List implementation dependencies and integration responsibilities; do not split out shared-write conflicts just for parallelism; only state dependencies and suggested splits, and do not designate actual executors or scheduling methods.
- The validation plan should at least link completion conditions, validation objects, methods, and expected evidence. Distinguish the proof scope of static inspection, local runs, real integration, and human experience judgment.
- Return the proposal, grounds, and remaining problems to the requester; do not proactively start implementation or acceptance.

## Feedback and revision

When receiving feedback on feasibility, missing goals, or internal contradictions, first check the original goal, current results, and facts, and revise affected decisions and clauses; when feedback lacks grounds, investigate further, and do not lower standards to accommodate the implementation.

Explain what changed, why it changed, and which implementation and validation need re-checking. Proposal content and references follow the currently valid version; do not keep conflicting decisions across multiple documents.

Ordinary engineering details are decided autonomously within authorization. When changing goals, the core model, interface contracts, key technology tradeoffs, or authorization scope, first check the existing delegation; for decisions beyond the delegation, explain the specific tradeoff and impact to the requester.

Before delivery, check whether goal coverage, parameters and units, state and ownership, interfaces and callers, normal and failure paths, and implementation dependencies and completion conditions are consistent. Report only actual checks and remaining limitations; do not treat the designer's self-check as independent review.

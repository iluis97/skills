# Java coding rules

The following rules apply only to Java; rules for Lombok, MyBatis-Plus, etc. take effect only when the project already uses the corresponding dependency.

## Lombok and object modeling

- Use Lombok to simplify ordinary beans, requests/responses, configuration objects, and enums; choose getters, setters, constructors, builders, and logging annotations as needed, and make constructors meet framework instantiation requirements.
- Mutable beans follow the `@Data` style, read-only objects expose only reads; confirm the generated `equals`, `hashCode`, and `toString` are appropriate. When inheritance, entity associations, or sensitive fields are involved, control them explicitly to avoid recursion or leakage.
- Injection style follows the target module; when there is no convention and Lombok is used, `@RequiredArgsConstructor` with `private final` may be used.
- Simple, stable response conversions may use `static of(...)` with explicit field-by-field mapping; when a unified conversion component already exists, prefer it.
- Reuse the entity's common base class fields and table mapping conventions; use `@EqualsAndHashCode(callSuper = true)` only when superclass fields should participate in equality.

### Prohibitions

- **Builder instead of validation**: never use `@Builder` in place of required-field validation, because the builder does not run validation in the constructor and missing fields flow downstream.
- **Applying annotations indiscriminately**: never add `@Builder` to all classes by default, or uniformly add `@EqualsAndHashCode(callSuper = true)` without judging equality semantics.
- **Batch-rewriting injection**: never batch-replace existing code just to unify injection style, because batch replacement expands review scope and introduces unrelated risk.

## Enums

- Store the enum's code and description in fields initialized by the constructor, and expose explicitly defined stable codes.
- When using Lombok, `@Getter`, `@AllArgsConstructor`, and `private final` attributes may be used; naming, code type, and dictionary annotations follow the project.

### Prohibitions

- **Using ordinal as an external code**: never use `ordinal()` as an external code, because once enum order changes, stored external values change.
- **Forcing enum form**: never force the `Enum` suffix, `Integer` code type, or constructor annotations against project conventions.

## Type modeling

- When the target Java version supports them and the project already uses them, use records for immutable data and sealed types with switch pattern matching for finite variants; when adding a variant, let the compiler flag unhandled branches.
- Parse external input, configuration, and messages into domain types at the boundary; do not let `String`, `Integer`, or `Map<String, Object>` carry multiple meanings in the business layer, or retrieve values through casts.
- Values with different semantics but the same primitive type (e.g. user ID, order ID) are not passed to each other or distinguished by string concatenation; when the project has value objects, wrapper types, or a unified ID type, follow them.
- When the project does not use the above features, follow existing enum, class hierarchy, validator, or constant conventions, and do not upgrade the language version or introduce new dependencies for this.

### Prohibitions

- **Type-erasure-style modeling**: never pass known business structures with `Object`, raw-type collections, or `Map<String, Object>` and retrieve them via casts; when existing project conventions or external protocols require it, convert to domain types at the boundary before use.

## Javadoc

- Handwritten classes, interfaces, methods, and constructors (including private methods) added in this change or whose contract or business semantics changed must provide or update Javadoc; fields, constants, and enum items follow the business comment rules for entry points.
- Describe responsibilities, behavior, invocation preconditions, side effects, boundaries, and failure semantics; describe according to the actual contract and do not pad tags for parameters, return values, or exceptions that do not exist.
- Reuse inherited documentation for overriding methods only when it is complete and accurate; implementation-specific constraints, side effects, or failure behavior must be added.
- Check that the documentation involved in this change is consistent with the implementation; do not batch-fill historical declarations that are not affected; handle generated code per project conventions.
- Place Javadoc for classes, methods, constructors, and fields above the entire annotation block of the declaration; when there are no annotations, place it directly above the declaration.

# Reflex v0.2 architecture

## Decision boundary

An application registers a name, revision, finite input schema and label set.
Contracts contain 1–8 string fields with 1–64 categorical values each. Canonical
ordering makes dictionary order irrelevant. Strings must be nonblank and at most
256 characters. The application owns the fallback callable. Reflex never interprets
a label as an action, imports executable models or evaluates generated expressions.

```text
verified event -> contract checks -> incremental path indexes -> SQLite journal
request -> current handle? -> validate -> evidence checks -> proposal or abstention
                                             |
                                    mode selects label source
                                             |
                                     persisted counters
```

`runtime.py` implements registration, routing and persistence. `adaptive.py`
knows only categorical data. Neither imports the simulator or evaluator. A
successful `decide` records a source and reason. Only the caller can attest
that a training event was checked. Shadow comparisons cannot certify correctness.

## Learning and invalidation

A path is a conjunction of equality tests, equivalent to a branch of a
categorical decision tree. A path such as `a=1 AND b=0 AND c=1` can isolate a
nested exception. The model enumerates all feature subsets of size 1 through
`depth` (default 3, maximum 4). There are at most 162 projections per context
with eight features. Each projection indexes label counts and distinct full
contexts. Repeating an event ID is idempotent, and changing its content is an
error. Repeated identical contexts do not increase support for generalization.

1. Reject invalid inputs, stale handles and contradictory exact contexts.
2. An exact context can route after `minimum` verified events overall and
   `support` agreeing event IDs for this context. Defaults are 16 and 4.
3. Generalization needs `minimum` distinct contexts overall. Each matching
   hypothesis needs a single observed label and `support` distinct contexts.
   An empty set or any disagreement forces fallback.
4. For a new full context at least one agreeing path must have witnessed all
   pairs of remaining feature values **within that path**. With fewer than
   two free fields require the remaining assignment. Each pair can have a
   different witness. The check is conservative, but higher-order gaps remain.

A counterexample immediately disqualifies each impure path. More specific
paths can become usable as evidence accumulates. Conflicting exact labels
quarantine the context for the rest of the evidence history. Explicitly
correct bad evidence through a reviewed rollback or start a fresh revision.
A silent policy change cannot be detected from unlabelled traffic. Explanations
show applicable paths, labels and support or a reason for abstaining. Inspected
candidate rules still require the global and per-request checks above.

Updates cost one pass over the bounded projections. Pair checks can scan the
matching contexts for each residual pair. The event journal, context sets
and version history grow with use. This design targets small offline studies.

## Persistence and portability

Use one owner per SQLite database. Each registration change starts an empty
epoch. Epochs prevent silently resurrecting rules if a revision string is reused.
Every observation appends a version. A write checks the head in an immediate
transaction. Reopening replays the epoch. Rollback and import append replacement
snapshots, leaving the old history available. Version numbers are database-wide,
and rollback checks name and epoch. Counters span epochs and survive rollback.
Separate processes coordinating live decisions would need stronger synchronization.

Format 1 JSON stores name, contract, activation, evidence and declarative
`when` lists of field/value pairs with a label and support. Import rebuilds the
indexes and requires the entire canonical bundle to match before committing.
Exact matches use all fields. No executable expressions are permitted. JSON
validation establishes internal consistency only. A trusted operator must
check provenance, data size, revision and freshness. Storage is unencrypted.

## Simulator and evaluation

`sim/core.py` maintains per-task state. Each workflow uses earlier decisions as
later inputs. External task attributes determine whether the fourth step runs.
Each terminal tool produces a distinct simulated artifact or fails after one
backup attempt. Failure probability rises from 4.5% to 12% under shift. Backup
success depends on the tool. A task passes only when every decision passes
its independent conformance check and a final artifact exists.

| Workflow | Decisions | Difficult cases and new policy |
| --- | --- | --- |
| Coding | Project, packages, tests, runner | Missing locks, mixed manifests, macOS workspaces. Expand the pnpm pin to all workspaces with a JS lock. |
| Support | Intent, priority, escalation, desk | Unclear topics, blocking outages, repeat contacts. Page all overdue tickets. |
| Documents | Classification, extraction, validation, archive | Conflicting markers, blurred scans, table layout. Protect signed agreements even without a personal marker. |

Each simulated agent implements a heuristic and makes a random different-label
slip with probability 1.5%. Separate validators check labels against constraints.
The agent and validators share the same synthetic assumptions. This is a limited
model of ambiguity and errors. Random slips are drawn before routing even when
the fallback is skipped, keeping future random draws aligned across systems.

`evaluate.py` supplies verified training receipts from disjoint calibration
tasks. A receipt certifies one decision given its actual inputs, even if a later
step fails. Scored tasks use a separate seed range and never update any system.
The router receives a step and public feature values. The scorer alone checks
held-out answers. Exact cache stores verified complete inputs, Guarded uses
the original implementation, and Reflex uses the SDK's read-only proposal
path. The harness applies adaptive fallback uniformly and times prediction
without tool work, fallback cost or SDK counter writes.

`verify.py` pins the unchanged manifest and checks the R0 files against it.
Only the root agreement, README, verifier and previously empty package entry
point can differ among original files. The explicit R2 inventory admits the
demo database separately. This detects accidental edits. Review the verifier,
SDK imports and diff before running untrusted changes.

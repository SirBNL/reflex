# Runtime architecture

The host registers a finite categorical contract. One to eight string fields each have one to 64 values. The same vocabulary limits apply to output labels. Tokens must be nonblank strings of at most 256 characters. Canonical field order makes requests independent of dictionary insertion order. Invalid serving inputs raise `ValueError` before a callback. `explain` instead returns a schema abstention.

| Component | Responsibility |
| --- | --- |
| [SDK](../reflex_decisions/sdk.py) | Validate contracts, control callbacks, bind revisions and persist transactions. |
| [Evidence policy](../reflex_decisions/policy.py) | Track confirmed contexts, disagreements, freshness and audit priority. |
| [Journal](../reflex_decisions/journal.py) | Replay typed records, associate delayed feedback and enforce event identity. |
| [Frozen R3](../reflex_lab/r3.py) | Build categorical conjunctions, check local witnesses and require agreement. |
| [Offline comparison](../reflex_decisions/benchmark.py) | Keep simulated policies and scores outside inference. |

## From evidence to a proposal

One uncontradicted verified example allows exact reuse. Generalization normally requires 12 distinct confirmed contexts, paths of one to three fields and four distinct witnesses per supported pure path. All supported matches must agree. At least one must witness each remaining value locally and each pair of input values must have been observed with the proposed label. These checks do not prove that the joint assignment is safe.

The v1 index contains one entry per confirmed context. Agreement updates recency but cannot increase distinct support. A conflict removes the old entry and rebuilds the derived index from unaffected confirmed values. Pending evidence cannot serve as a witness. Matching retired or disputed branches block generalization. A fully confirmed exact value can still serve. Rebuilding is linear in confirmed contexts times the bounded number of projections. Ordinary new examples update only matching cells. See [audit and recovery](auditing.md).

## Storage, ownership and recovery

A runtime serializes operations with a reentrant lock and rejects callback re-entry. Threads using the same handle are supported. Keep callbacks bounded and do not wait on a worker that needs this runtime. `adecide` runs the whole synchronous operation on a worker. Cancellation does not cancel an in-flight call. There is no distributed ownership protocol.

Each SQLite row stores a database-wide version, decision name, epoch, canonical specification, operation, JSON payload and cumulative counters. The SDK checks the current head before callbacks and again under `BEGIN IMMEDIATE`. A successful append commits the record and counters together. A failed write reconstructs the previous local view. A stale handle raises `StaleHandle`. Only one owner should write a database. External requests cannot be rolled back if a process crashes before commit.

Registration with a new schema, policy, limits or revision starts a cold epoch, including a new budget. Reusing an old revision string does not resurrect its history. Open resumes stored settings. Rollback and import append replacement evidence snapshots, invalidate outstanding tickets, retain local spending and preserve earlier versions in the database. They restore the snapshot's logical evidence clock. A rollback can therefore revive stale knowledge. Recheck provenance and freshness before enabling adaptive use.

Exports contain replay records and derived rules. Import rebuilds them and compares the entire canonical structure. Snapshot consistency cannot authenticate a verifier. Only accept size-bounded, trusted exports for the same name and specification. Journal rows, tickets and logs grow with use. SQLite and exported records are unencrypted. Even shadow traffic is recorded.

The [original R2 architecture](R2-architecture.md), including the workflow simulator, is preserved separately.

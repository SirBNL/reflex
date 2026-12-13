# Limits of this release candidate

- A pure path and witnessed pairs can hide higher-order exceptions. The rare-exception study missed 15 of 17 occurrences over the long runs. Randomized auditing offers no finite detection guarantee.
- One verified example enables exact reuse. Two wrong confirmations can teach a wrong correction. A conservative alarm also interrupts good rules when a verifier is noisy.
- Evidence age uses request counts. Quiet periods do not age evidence. Rollback and import restore logical history, so a trusted operator must check recency.
- Labels and feature vocabularies are small and closed. Reflex has no semantic understanding, open-ended generation, authorization logic or action executor.
- One SQLite owner, serialized callbacks, full replay on open and unbounded history favor modest local workloads. A conflict can rebuild the complete derived index. There is no retention policy, encryption, crash-proof external billing or cross-process callback coordination.
- JSON validation checks consistency. It cannot authenticate evidence, bound untrusted input costs or repair maliciously forged history. Keep exports private and use trusted sources.
- Simulated fallback prices, error rates, policies, traffic and verifier independence can all differ from a deployed application. The synthetic study does not demonstrate production readiness. See [full results](../reports/V1.md).

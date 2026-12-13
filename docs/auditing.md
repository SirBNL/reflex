# Audits, disagreement and recovery

```python
from reflex_decisions import Audit, Reflex

policy = Audit(seed=71, budget=20, window=100, rate=.02,
               interval=20, max_age=500, confirmations=2)
with Reflex("queues.db", mode="adaptive", audit=policy) as lab:
    desk = lab.register("desk", {"topic": ["payments", "delivery"]}, ["help", "finance"])
```

## Selection and spending

The defaults above use seed 0 unless specified. The audit clock advances once per adaptive decision or calibration request for a given named registration. Shadow traffic only calls the fallback and records its result metadata. The host can still explicitly submit feedback. Logical age counts requests, so it does not detect wall-clock staleness during downtime.

1. Unresolved ordinary requests call the host. A quarantined input requests verification on each visit while budget allows.
2. On eligible proposals, the twentieth visit since the last accepted verification of this input is due. So is an answer whose freshest matching path has age at least 500. The deadlines remain due until refreshed.
3. Otherwise derive a uniform draw from the first and only eight-byte BLAKE2b digest of the seed, name and logical request count separated by slashes. The probability is the base rate times the sum of an exact weight of one or generalized weight of two, fractional age and the maximum local miss count in the last eight verified comparisons. Cap at one. A seed makes a replay predictable. Do not rely on unpredictability for security.
4. Each non-overlapping 100-request window allows 20 attempted checks. High-risk cases have higher probabilities, without a reserved quota. Earlier traffic can exhaust the allowance. Zero budget still enforces due abstentions. `Audit(enabled=False)` disables selection and deadlines for ablation. Verified conflicts still quarantine.

| Situation | Callback and evidence behavior |
| --- | --- |
| Not due | Eligible adaptive label returns automatically. |
| Due, confirmed | Return the matching proposal and record one independent receipt. |
| Mismatch or recovery check | Use the host fallback this time, even on the last required confirmation. Charge both requests. |
| Budget exhausted or no verifier supplied | Fall back without charging an audit. No evidence is added. |
| Verifier returns `None`, times out or raises `ConnectionError` | Charge the attempt, fall back and leave a ticket for later feedback. |
| Invalid label or other callback exception | Charge attempted calls, journal the failure and propagate the exception. Invalid data never teaches. |

The SDK cannot prove independence. Use separate ground truth or review. `learn=False` permits a check to veto an answer without accepting evidence or issuing a ticket. It is designed for sealed scoring. The verifier still costs a call. `explain` is read-only and bypasses audit selection. Never use it as an adaptive routing shortcut.

## How correction works

A single verified disagreement is a conservative local alarm. It could indicate drift, a hidden interaction or verifier noise. The detector makes no statistical significance claim. It retires contradicted supported paths, quarantines that input and removes its old exact witness. Other verified contexts stay intact. A rolling eight-comparison error history increases sampling on unreliable paths. As individual cohorts change, each can recover on its own schedule.

The disagreeing receipt starts a new streak. Two agreeing outcomes from distinct, ordered requests restore the exact label by default. A contrary outcome resets the streak. A retired path can return only when pure again with at least the configured support in distinct post-alarm contexts. History distinguishes retirement, quarantine, reset, late delivery and revalidation.

`feedback(event_id, ticket, label)` binds the receipt to the original input and request order. Resending identical event content is a no-op. Conflicting reuse of an ID, a second receipt for a closed ticket or a ticket from a replaced state is rejected. An older delivery for an input with newer verified evidence is recorded as late and cannot overwrite it. Use `observe` only for independent observations already ordered by arrival. No finite policy guarantees detection, particularly for sparse exceptions.

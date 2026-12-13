# Reproducing the study

Run the following commands at the checkout root. Choose new output paths outside the source tree. No command contacts a provider.

```sh
python verify.py
python -m reflex_lab.compare --output /tmp/reflex-frozen-r3.json
python -m reflex_decisions benchmark --dev --output /tmp/reflex-development.json
python -m reflex_decisions benchmark --output /tmp/reflex-final.json
python -m tools.compare_results reports/V1.json /tmp/reflex-final.json
```

[Results](../reports/V1.md) · [Raw JSON](../reports/V1.json) · [Evaluation driver](../reflex_decisions/benchmark.py) · [Frozen scorer](../reflex_lab/evaluate.py)

Development seeds are 41011 and 41017. Final seeds are 85001, 85009 and 85021. Each run binds the sampling seed to its stream seed. All methods use the same domain and task random draws, including slips on skipped calls. Systems can see different later features when earlier choices differ. The evaluation does not tune on final labels. Replays check reproducibility and are not additional independent trials.

## Sealed workflow study

The frozen sampler runs each domain twice per seed with a cold announced revision. Each revision has five 100-task windows of 60 temporal, 25 shifted and 15 adversarial tasks, separated by four 24-task calibration batches. Every calibration call costs one unit, including failed receipts. Training accepts only externally checked purchases or separately requested independent checks. Exact cache and R2 purchase the full batches. The stronger cache skips verified repeats. Adaptive R3 uses its original batch forecast. V1 buys unresolved cases and applies audits on both calibration and scoring traffic. The ablation sets only `enabled=False`.

During scoring, the harness calls the SDK with a constant fallback and `learn=False`. An abstention invokes the actual paired simulator fallback once outside the timed section. On selected proposals, a separately charged, deterministic, slip-free simulator agent supplies a cross-check. Its answer can veto reuse on that request. It cannot update evidence, refresh eligibility or issue a feedback ticket. No score, conformance label, tool outcome or scoring receipt enters training. Request counts and audit budgets still advance. This provider shares synthetic assumptions with the simulator. No independent real-world verifier was studied.

A separate **common input probe** gives each learner the same accepted receipts from 96 full calibration tasks per revision. It uses a disjoint 100-task always-agent trace at the revision base seed plus 90,000, filters step and full inputs already seen in calibration, and compares proposals with no state updates. Probe work is diagnostic and excluded from serving economics.

## Online challenges

Every learner starts with the same 30 paid observations from the binary regression, excluding the two inputs beginning with four ones. Always-agent needs no learning. Initial label L applies to leading one, R otherwise. Every request is a single simulated decision task. An exact fallback provides the correct result for one call. Its response is never ingested. There is no blanket stream of free labels. Only requested audits reveal a receipt **after** the proposal. Frozen systems lack this selection mechanism and stay fixed. These experiments isolate the cost of the deployed policy, without comparing every learner under identical paid feedback.

- Hidden repeats the withheld 11110 exception 100 times. Rare selects it with 1% probability, otherwise a stable control input.
- Abrupt flips a known context one quarter of the way through. Gradual samples four known cohorts uniformly, switching them at 1/4, 3/8, 1/2 and 5/8 of the horizon.
- Noisy change and noisy stable flip 10% of verifier labels independently and delay them uniformly by 1–7 requests. Selected calls return unavailable immediately, pay both verification and fallback, and queue ticketed feedback. Delivery precedes the next eligible decision. Pending receipts at the horizon remain censored. Streams of 40 and 400 decisions reuse paired random prefixes and are correlated.

Detection counts a quarantine linked to a correct changed receipt. Other quarantines count as false alarms, including responses to verifier corruption. Delay is the zero-based number of requests from the first affected exposure through alarm delivery. Recovery is the start of three consecutive correct automatic visits to that changed input at or after detection, measured from first exposure in stream requests. A null means unobserved, never zero. Each change records errors up to recovery or censoring. Overall error includes any later relapse. A pre-existing quarantine can mask a change without producing a new detection.

## Reading the numbers

- Raw coverage = automatic returns / scored decisions. Conditional error = wrong automatic / automatic, undefined when coverage is zero. Success requires all decisions correct and a final artifact on the workflow suite.
- Equivalent calls = fallback + calibration + audit price × attempts. Net = 1 − equivalent / decisions. Default price is one. The fivefold sensitivity uses the same trace. `verified` counts accepted calibration purchases, `training_audits` is a subset of audits. External observation costs are manually charged in the demo and stress suite.
- The break-even estimate is calibration calls divided by (automatic − audits) per decision at the measured unit price. It is undefined without positive marginal savings. No token, monetary or infrastructure savings are implied.
- JSON includes pooled, per-seed, per-domain and crossed workflow counts, plus each online trial. Compare counts across reruns. Timings vary with hardware and load. Online learning times cover initial training and delayed feedback, synchronous audit ingestion is timed in the decision path. V1 journal timings include serialization, transaction and head check. All timing uses the monotonic performance counter.

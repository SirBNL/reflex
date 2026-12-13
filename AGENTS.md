# Reflex v0.2 · R2 working agreement

The R1 experiment is closed. START.txt, docs/R1.md, the original plan and the
R1 experiment skill are historical context. Their ticket, file list, budget
and Candidate gate do not govern R2.

Use CPython 3.12 and the standard library. Work locally on synthetic examples.
No live operations, dependencies, paid services, shell execution in application
code, delegation, publication or pushes. Reflex selects labels only. Never
execute learned text. Validate inputs and require externally verified evidence.
Keep simulator policies and scoring out of inference. Never train on evaluation
labels, predictions or agreement with an agent.

Preserve manifest.json and every R0 fixture, test, reference, learner, evaluator
and check. Run python verify.py from the repository root on reviewed changes.
Keep new tests offline. Report failures, abstentions, label budgets and seeds.
Separate measured local timings from simulated estimates. Review the diff before
merging. The manifest is a regression check, not a security boundary.

## V1 release agreement

Keep the R0 agreement and manifest, R2 and R3 sources, tests, reports and CLI
frozen. The original architecture is archived at docs/R2-architecture.md.
The v1 package lives in reflex_decisions. Add inventory paths explicitly in
verify.py. Never suppress unexpected files, relax the original checks, change
a frozen hash or replace a stored benchmark to make a run pass.

Use CPython 3.12. The runtime has no third-party dependencies. Packaging uses
local setuptools and wheel outside the checkout. Examples and evaluation
must run offline by default. Never exercise the optional live transport during
development or verification. The host owns actions. Never interpret labels as
code. Keep simulations out of serving and count all verification attempts.

Use development seeds for iteration. Do not select policies using final labels.
Keep sealed scoring separate from online, post-proposal feedback. State missed
and censored changes, false alarms, all costs and timing limitations. Run
targeted unittest modules while iterating. Before release run
`python -m tools.release_check` on Linux. It includes `python verify.py`,
paired R3 and V1 replay and an offline isolated wheel smoke test. Review
source changes, generated evidence and documentation before distribution.

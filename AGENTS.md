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

# Reflex · decision lab 0.1

**راهنمای فارسی و برنامه پروژه** — [برنامه](docs/PLAN.fa.md) · [پرامپت یک‌مرحله‌ای](START.txt) · [مأموریت](docs/R1.md)

Can a learner ask a few useful questions before recommending a shortcut to an agent?
This is a small, offline experiment. It makes shadow suggestions and has no tool executor.
The development gate fails on a known exception. No token, cost or production claims.

## Reproduce

From this directory use CPython 3.12 with its standard library. No install or keys.

```sh
python check.py
python grade.py
```

The first command discovers tests and checks all 60 benchmark rows against a frozen
reference. The second runs the R1 public gate on Candidate when present, otherwise on
Guarded. The initial result should say **development_gate = false**. This is the known
research problem. Do not edit the evaluator to turn it green. Review any returned code
before running it. Run tests only on trusted, reviewed changes.

## How to read the experiment

- Each example has five binary features. All 32 combinations are enumerated.
  Eight initial examples confound three features. A seeded shuffle splits the remaining
  examples between a 12-item query pool and 12 held-out examples. Forty repeated splits
  share examples. Scores sum decisions across splits, not unique observations.
- Simple labels follow one feature. Interaction labels switch between two features
  according to a third. The exception requires two simultaneous conditions to switch.
  These synthetic rules are not package manager advice.
- Learner builds minimum-width consistent lookup tables, requiring agreement and
  repeated evidence. Guarded keeps all consistent single keys and conditional switches.
  Unknown cells block a suggestion. At least one agreeing cell needs two observations.
  Predictions hold only within a declared revision and schema. Invalidation by revision
  requires the caller to update the revision. No automatic drift detection.
- Active selection prioritizes disagreements and breaks ties by unknown cells in Guarded.
  Passive takes the next shuffled example. Both use the same label budget, even when
  active selection has no preference. The query generator never sees test examples.
- Coverage = suggested / total. Conditional error = wrong / suggested. No suggestions
  gives undefined error. Shadow suggestions are never executed. The baseline uses
  in-memory refitting, small finite domains and externally supplied labels. Do not use
  it for deployment, sensitive data or autonomous actions.

[Reference results](reports/bench.json) · [Baseline gate](reports/baseline.json) · [Experiment rules](AGENTS.md)

The next question is whether a candidate can catch omitted conditions without just
refusing everything. The public gate is a development heuristic. A separate review
on fresh tasks is required even if it passes.

## Codex Cloud · R1

Keep AGENTS.md and .agents/skills at the repository root. Start a single task with
the contents of START.txt. Use Python 3.12 and no dependency setup. Run
`python verify.py` from the root before and after the task. This checks file hashes,
the frozen experiment and the evaluator. BASELINE_OK with a false development gate
is expected before R1. R1_FILES_OK does not imply the candidate met the research goal.
Review the diff, including the verifier and manifest, before executing a returned patch.
The manifest detects accidental edits and is not a security boundary.

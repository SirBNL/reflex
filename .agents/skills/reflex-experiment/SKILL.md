---
name: reflex-experiment
description: Run one bounded offline Reflex decision-learning experiment and return a reproducible result with abstentions, errors and a falsifying case.
---

1. Load AGENTS.md and the assigned ticket. The launch prompt may reduce scope or budget.
2. Check the baseline once. If it differs, stop with the smallest reproducer. Avoid large logs.
3. Identify the assumption violated by one example. Write a deterministic regression case first.
4. Implement one generic change behind the current API. Keep evaluation labels inaccessible.
5. Compare at equal label budgets. Report answers / total, errors / answers and abstentions separately.
   Zero answers give undefined precision. Distinguish repeated splits from independent observations.
6. Run the required checks, record the strongest failure that remains and return the permitted files.
   Do not tune against labels, hide failures, modify the gate or begin a follow-up ticket.

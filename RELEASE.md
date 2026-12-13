# Reflex v1.0.0

First version of the experimental, offline-verified SDK. The PEP 440 version is `1.0.0`.

## Review highlights

Audited decisions remain open to independent correction. The SDK now charges failed checks, isolates unreliable evidence and recovers after fresh confirmations. Existing `reflex_lab` imports retain historical behavior. Use the [new quickstart](docs/quickstart.md) for v1.

In [paired synthetic evaluation](reports/V1.md), auditing reduced net savings from 45.90% to 42.48% and cut repeated hidden-exception errors from 300 to 36. Short gradual changes often escaped detection. At five times the audit cost the strong repeat-skipping cache was cheaper. These results do not predict production performance.

Tested on Linux with CPython 3.12.14 and 3.12.16; hosted CI passed on the release candidate. The optional live provider remains untested. Review data retention, verification reliability, audit pricing, concurrency limits and migration before deployment. MIT licensed. The distribution has not been published to PyPI; registry naming remains unverified.

## Suggested repository metadata

**Description**
Local Python decision runtime for AI agents. Learn categorical routing rules from verified outcomes, audit confident predictions and fall back under uncertainty.

**Topics**
`python` `ai-agents` `decision-rules` `online-learning` `concept-drift` `sqlite` `model-agnostic` `agent-routing` `reproducible-research`

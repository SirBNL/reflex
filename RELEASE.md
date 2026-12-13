# Reflex v1.0.0-rc.1

Local review candidate based on `SirBNL/reflex` main at `70cad97`. The PEP 440 version is `1.0.0rc1`.

## Review highlights

Audited decisions remain open to independent correction. The SDK now charges failed checks, isolates unreliable evidence and recovers after fresh confirmations. Existing `reflex_lab` imports retain historical behavior. Use the [new quickstart](docs/quickstart.md) for v1.

In [paired synthetic evaluation](reports/V1.md), auditing reduced net savings from 45.90% to 42.48% and cut repeated hidden-exception errors from 300 to 36. Short gradual changes often escaped detection. At five times the audit cost the strong repeat-skipping cache was cheaper. These results do not predict production performance.

Tested locally with CPython 3.12.14 on Linux. The live provider path and hosted CI have not run. Review data retention, verification reliability, audit pricing, concurrency limits and migration before deployment. No license was added. Distribution terms and registry naming remain owner decisions. No tag, package or release was published.

## Suggested repository metadata

**Description**
Local Python decision runtime for AI agents. Learn categorical routing rules from verified outcomes, audit confident predictions and fall back under uncertainty.

**Topics**
`python` `ai-agents` `decision-rules` `online-learning` `concept-drift` `sqlite` `model-agnostic` `agent-routing` `reproducible-research`

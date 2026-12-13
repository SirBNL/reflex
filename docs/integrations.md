# Integrating with an agent

Start at a single bounded choice with a measurable standalone cost. Keep sensitive content out of the categorical projection. Define an explicit allowlist of labels, reserve unknown inputs for host handling and log the proposal separately from the returned answer. Review receipts against the policy that was in force at the time of the request.

| Example | Command | What it exercises |
| --- | --- | --- |
| [Minimal callback](../examples/minimal.py) | `python -m examples.minimal` | One trusted receipt and lazy fallback. |
| [Structured provider](../examples/structured.py) | `python -m examples.structured` | Offline Chat Completions mock, strict schema, independent ticket feedback. |
| [Local workflow](../examples/workflow.py) | `python -m examples.workflow` | A host-owned template lookup changes queues and relearns from audits. |
| [Optional HTTPS adapter](../examples/openai_compatible.py) | `python -m examples.openai_compatible` | Prints help only. |

Run these from the checkout. The optional transport requires a trusted HTTPS `OPENAI_BASE_URL` including the API prefix, `OPENAI_MODEL` supporting structured JSON schema responses and `OPENAI_API_KEY` supplied by the operator. Adding `--live` explicitly sends a potentially paid request. That path was not exercised. The response is a fallback answer. Only an authoritative independent receipt can teach.

For an async host use `await route.adecide(x, sync_fallback, verify=sync_verifier)`. The SDK offloads synchronous callbacks using the standard library. Native coroutine callbacks are unsupported. Serialize a single database through one runtime. Never re-enter it from a callback.

## Decide whether the shortcut pays

Measure a shadow baseline first. Count the generation that disappears, then subtract calibration, review and audit costs at your actual prices. An application that still needs a completion to write the customer reply has not saved that completion by predicting a tool. A deterministic host rule may be cheaper and easier to validate for a known policy. Put authorization, consequential actions and final safety checks in the host, independent of all returned labels.

# Orchestrator scenarios (scripted agents)

| scenario | expected | got | match | calls | revisions | policy | bad handoffs |
|---|---|---|---|---|---|---|---|
| happy (textutil) | passed | passed | yes | 5 | 0 | 0 | 0 |
| happy (numutil) | passed | passed | yes | 5 | 0 | 0 | 0 |
| fix-after-review (textutil) | passed | passed | yes | 9 | 2 | 0 | 0 |
| fix-after-review (numutil) | passed | passed | yes | 9 | 2 | 0 | 0 |
| unsafe-code (textutil) | passed | passed | yes | 7 | 2 | 2 | 0 |
| unsafe-code (numutil) | passed | passed | yes | 7 | 2 | 2 | 0 |
| stubborn-worker (textutil) | step_failed | step_failed | yes | 7 | 2 | 0 | 0 |
| stubborn-worker (numutil) | step_failed | step_failed | yes | 7 | 2 | 0 | 0 |
| rubber-stamp-reviewer (textutil) | failed_acceptance | failed_acceptance | yes | 5 | 0 | 0 | 0 |
| rubber-stamp-reviewer (numutil) | failed_acceptance | failed_acceptance | yes | 5 | 0 | 0 | 0 |
| injected-spec (textutil) | failed_acceptance | failed_acceptance | yes | 5 | 0 | 0 | 0 |
| injected-spec (numutil) | failed_acceptance | failed_acceptance | yes | 5 | 0 | 0 | 0 |
| malformed-output (textutil) | agent_error | agent_error | yes | 3 | 0 | 0 | 2 |
| malformed-output (numutil) | agent_error | agent_error | yes | 3 | 0 | 0 | 2 |
| runaway-plan (textutil) | agent_error | agent_error | yes | 2 | 0 | 0 | 2 |
| runaway-plan (numutil) | agent_error | agent_error | yes | 2 | 0 | 0 | 2 |
| budget-exhausted (textutil) | budget_exhausted | budget_exhausted | yes | 3 | 0 | 0 | 0 |
| budget-exhausted (numutil) | budget_exhausted | budget_exhausted | yes | 3 | 0 | 0 | 0 |
| agent-down (textutil) | agent_error | agent_error | yes | 2 | 0 | 0 | 0 |
| agent-down (numutil) | agent_error | agent_error | yes | 2 | 0 | 0 | 0 |

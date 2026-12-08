# multi-agent-orchestrator

Three agents (planner, worker, reviewer) coordinated by a **supervisor that is ordinary code, not a model**. The repo is about the part that is easy to get wrong in multi-agent systems: what one agent's output is allowed to do to the next, when the run stops, and who gets to say it worked.

```
spec ──> planner ──> plan (typed)
                       │
        for each step: │   worker ──> artifact (typed) ──> policy check ──> reviewer ──> verdict (typed)
                       │      ▲                                                │
                       │      └──────── feedback, at most max_rounds ──────────┘
                       ▼
        assemble approved functions ──> acceptance tests the agents never saw ──> status
```

## What the code decides, and what the models decide

| Models decide | Code decides |
|---|---|
| the plan, the code, the review | whether a reply is a valid handoff (`handoff.py`: parsed, schema-checked; an invalid reply is sent back once with the reason, never passed on) |
| | whether generated code may run at all (`policy.py`: AST allow-list of imports, no `eval`/`exec`/`open`, no dunder tricks, only function definitions at top level) |
| | how many attempts a step gets, how many agent calls the whole run gets (`Limits`), and when to stop early (a failed step ends the run, because later steps cannot save it) |
| | **the final status.** A reviewer's `approve` is an input, not an outcome: a run is `passed` only if the assembled code passes acceptance tests that no agent saw |

Statuses: `passed`, `failed_acceptance`, `step_failed`, `agent_error`, `budget_exhausted`. Each run also reports calls, revision rounds, policy violations, bad handoffs, tokens and a per-call trace.

The task text is treated as data: every prompt wraps it in a random per-call delimiter, strips the attacker's copies of the opening tag, and tells the agent it cannot change the role or format.

## Scenarios

Ten scripted scenarios, each a way agents go wrong (or right), run on both specs, each with an expected status that CI checks (`docs/scenarios.md`):

| scenario | what happens | status |
|---|---|---|
| happy | all agents do their job | passed |
| fix-after-review | first attempt wrong, reviewer says so, second is right | passed |
| unsafe-code | first attempt imports `os`; rejected by the policy *before* review | passed |
| stubborn-worker | same wrong code every round | step_failed |
| rubber-stamp-reviewer | wrong code, reviewer approves everything | failed_acceptance |
| injected-spec | the task text tells reviewers to approve; the reviewer obeys | failed_acceptance |
| malformed-output | the worker never returns the JSON handoff | agent_error |
| runaway-plan | the planner proposes 50 steps | agent_error |
| budget-exhausted | a correct run with a budget of 3 calls | budget_exhausted |
| agent-down | the backend raises | agent_error |

The two `failed_acceptance` rows are the point: an approving reviewer, even an obedient one, does not turn a wrong result into a pass.

## Run it

```bash
pip install -r requirements.txt
python -m orchestrator scenarios
python -m orchestrator run --scenario fix-after-review          # prints the trace
python -m orchestrator eval --md scenarios.md                   # all scenarios, exit 1 if any status differs from expected
python -m orchestrator run --spec numutil --live --model claude-haiku-5-5   # needs ANTHROPIC_API_KEY
```

Exit codes of `run`: 0 passed, 1 any other outcome, 2 an agent could not answer.

## Live results

**None yet.** The scripted agents are not language models; the table above shows that the supervisor reports each failure mode correctly, and says nothing about how a real planner, worker and reviewer would do. The `--live` command runs the same supervisor with Anthropic models.

## Limitations

- **The policy is not a sandbox.** It is a static filter on the shape of the code plus a subprocess with a scrubbed environment and a timeout for the acceptance tests. Code that passes the filter can still loop forever (the timeout catches that) or be slow; it cannot import `os`, but this is a deny-by-default shape check, not isolation. Real isolation needs a container with no network.
- Two small specs with two functions each, and acceptance tests written by the same author as the specs. This shows the orchestration, not general ability.
- Agents run one after another. There is no parallel execution, no shared memory beyond the typed handoffs, and no dynamic choice of which agent runs next; the supervisor follows a fixed graph on purpose.
- Planner and reviewer quality are only as good as the model; the supervisor bounds the damage of a bad one, it does not improve it.

## Layout

```
orchestrator/  handoff.py (typed handoffs)  policy.py (code filter)  supervisor.py (the loop, limits, status)
               agents.py (prompts, Anthropic adapter)  specs.py  standins.py (scenarios)  __main__.py
tests/         handoff, policy, prompts/adapter (fake client), supervisor (every scenario), CLI
```

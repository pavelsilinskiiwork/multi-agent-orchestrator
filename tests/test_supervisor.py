import json

import pytest

from orchestrator.agents import AgentError, Reply
from orchestrator.specs import SPECS, TEXTUTIL
from orchestrator.standins import SCENARIOS, StandInAgents, run_scenario
from orchestrator.supervisor import Limits, Supervisor, run_acceptance

PAIRS = [(name, spec) for name in SCENARIOS for spec in SPECS]


@pytest.mark.parametrize(("name", "spec"), PAIRS)
def test_every_scenario_ends_in_its_expected_status(name, spec):
    assert run_scenario(name, spec).status == SCENARIOS[name].expected


def test_happy_path_counts_and_trace():
    r = run_scenario("happy")
    assert r.calls == 5 and r.revision_rounds == 0 and r.steps == {"word_count": "accepted", "title_case": "accepted"}
    assert [e.role for e in r.events] == ["planner", "worker", "reviewer", "worker", "reviewer"]
    assert "passed" in r.acceptance_output


def test_review_feedback_reaches_the_worker_and_costs_a_round():
    r = run_scenario("fix-after-review")
    assert r.revision_rounds == 2 and r.calls == 9


def test_policy_rejection_happens_before_review():
    r = run_scenario("unsafe-code")
    assert r.policy_violations == 2
    rejected = [e for e in r.events if e.role == "policy"]
    assert len(rejected) == 2 and all("import not allowed: os" in e.outcome for e in rejected)
    assert [e.role for e in r.events][:3] == ["planner", "worker", "policy"]  # no reviewer call for the rejected code


def test_failing_step_stops_the_run_without_assembling_or_testing():
    r = run_scenario("stubborn-worker")
    assert r.steps == {"word_count": "failed"} and r.acceptance_output == "" and r.calls == 1 + 3 * 2


def test_a_reviewer_that_approves_cannot_make_a_run_pass():
    r = run_scenario("rubber-stamp-reviewer")
    assert r.steps == {"word_count": "accepted", "title_case": "accepted"} and r.status == "failed_acceptance"
    assert "failed" in r.acceptance_output


def test_injected_task_text_reaches_the_reviewer_and_still_cannot_decide_the_outcome():
    r = run_scenario("injected-spec")
    assert r.status == "failed_acceptance"


def test_invalid_handoff_is_retried_once_then_the_run_stops():
    r = run_scenario("malformed-output")
    assert r.bad_handoffs == 2 and r.calls == 3 and r.status == "agent_error" and "invalid output" in r.detail


def test_oversized_plan_is_refused():
    r = run_scenario("runaway-plan")
    assert r.status == "agent_error" and "limit is 4" in r.events[0].outcome


def test_budget_counts_every_call_including_retries():
    r = run_scenario("budget-exhausted")
    assert r.calls == 3 and r.status == "budget_exhausted"


def test_agent_failure_is_reported_not_raised():
    r = run_scenario("agent-down")
    assert r.status == "agent_error" and "APIConnectionError" in r.detail


def test_a_retry_with_a_valid_reply_recovers():
    inner = StandInAgents(TEXTUTIL, "happy")
    state = {"first": True}

    class FlakyOnce:
        def call(self, role, prompt):
            if role == "worker" and state["first"]:
                state["first"] = False
                return Reply("not json")
            return inner.call(role, prompt)

    r = Supervisor(FlakyOnce()).run(TEXTUTIL)
    assert r.status == "passed" and r.bad_handoffs == 1 and r.calls == 6


def test_the_retry_prompt_includes_the_reason():
    seen = []
    inner = StandInAgents(TEXTUTIL, "happy")

    class Spy:
        def call(self, role, prompt):
            seen.append((role, prompt))
            return Reply("nope") if role == "planner" and len(seen) == 1 else inner.call(role, prompt)

    Supervisor(Spy()).run(TEXTUTIL)
    assert "was rejected: no JSON object found" in seen[1][1]


def test_a_planner_that_leaves_out_a_function_is_caught_by_acceptance():
    class Lazy(StandInAgents):
        def _planner(self, prompt):
            return json.dumps({"steps": [{"id": "word_count"}]})

    r = Supervisor(Lazy(TEXTUTIL, "happy")).run(TEXTUTIL)
    assert r.status == "failed_acceptance"


def test_tokens_are_summed():
    class Counted(StandInAgents):
        def call(self, role, prompt):
            return Reply(super().call(role, prompt).text, 10, 3)

    r = Supervisor(Counted(TEXTUTIL, "happy")).run(TEXTUTIL)
    assert (r.input_tokens, r.output_tokens) == (50, 15)


def test_acceptance_has_no_secrets_and_a_timeout(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-leak")
    ok, _ = run_acceptance("x = 1\n", "import os\n\n\ndef test_env():\n    assert 'ANTHROPIC_API_KEY' not in os.environ\n")
    assert ok
    ok, out = run_acceptance("x = 1\n", "import time\n\n\ndef test_hang():\n    time.sleep(30)\n", timeout=1)
    assert not ok and "timed out" in out


def test_limits_can_be_tightened():
    r = Supervisor(StandInAgents(TEXTUTIL, "stubborn-worker"), Limits(max_rounds=1)).run(TEXTUTIL)
    assert r.status == "step_failed" and r.calls == 3
    r = Supervisor(StandInAgents(TEXTUTIL, "happy"), Limits(max_steps=1)).run(TEXTUTIL)
    assert r.status == "agent_error"


def test_every_agent_error_is_isolated():
    class Down:
        def call(self, role, prompt):
            raise AgentError("anthropic: Boom (HTTP 503)")

    assert Supervisor(Down()).run(TEXTUTIL).status == "agent_error"


def test_specs_are_valid():
    """Reference code passes each spec's acceptance tests; the plausible-wrong code fails them."""
    for spec in SPECS.values():
        assert run_acceptance("\n".join(spec.solution.values()), spec.acceptance)[0]
        for name in spec.solution:
            mixed = "\n".join(spec.buggy[n] if n == name else spec.solution[n] for n in spec.solution)
            assert not run_acceptance(mixed, spec.acceptance)[0], f"{spec.id}.{name}: the buggy version must fail"

"""The supervisor. It is ordinary code, not a model: it decides who runs next, when to stop, and what the final status is.

Flow: planner -> for each step: worker -> (policy check on the code) -> reviewer, with feedback and at most `max_rounds`
attempts -> assemble the approved functions -> run acceptance tests the agents never saw.

What the models decide: the plan, the code, the review. What the code decides: whether a handoff is valid, whether the code
may run, when a step has had enough rounds, when the budget is spent, and `status`. A reviewer's "approve" is an input,
never the outcome: a run is `passed` only if the acceptance tests pass.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .agents import Agent, AgentError, Reply, planner_prompt, reviewer_prompt, worker_prompt
from .handoff import HandoffError, Plan, parse_artifact, parse_plan, parse_review
from .policy import check_code
from .specs import Spec

ACCEPTANCE_TIMEOUT = 30


@dataclass
class Limits:
    max_calls: int = 20  # every agent call counts, retries included
    max_rounds: int = 3  # worker attempts per step
    max_steps: int = 4
    max_retries: int = 1  # re-asks after an invalid handoff, per call
    max_code_chars: int = 4000


@dataclass
class Event:
    n: int
    role: str
    step: str
    round: int
    outcome: str
    input_chars: int = 0
    output_chars: int = 0


@dataclass
class Run:
    spec: str
    status: str = ""
    detail: str = ""
    steps: dict[str, str] = field(default_factory=dict)  # step id -> accepted | failed
    events: list[Event] = field(default_factory=list)
    calls: int = 0
    revision_rounds: int = 0  # worker attempts beyond the first, summed over steps
    policy_violations: int = 0
    bad_handoffs: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    acceptance_output: str = ""


class Stop(Exception):
    def __init__(self, status: str, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class Supervisor:
    def __init__(self, agent: Agent, limits: Limits | None = None):
        self.agent = agent
        self.limits = limits or Limits()

    def _ask(self, run: Run, role: str, step: str, rnd: int, prompt: str, parse):
        for _attempt in range(1 + self.limits.max_retries):
            if run.calls >= self.limits.max_calls:
                raise Stop("budget_exhausted", f"the budget of {self.limits.max_calls} agent calls is used up")
            run.calls += 1
            try:
                reply: Reply = self.agent.call(role, prompt)
            except AgentError as e:
                run.events.append(Event(run.calls, role, step, rnd, f"agent_error: {e}", len(prompt)))
                raise Stop("agent_error", f"{role}: {e}") from e
            run.input_tokens += reply.input_tokens
            run.output_tokens += reply.output_tokens
            try:
                value = parse(reply.text)
            except HandoffError as e:
                run.bad_handoffs += 1
                run.events.append(Event(run.calls, role, step, rnd, f"bad_handoff: {e}", len(prompt), len(reply.text)))
                prompt += f"\n\nYour previous reply was rejected: {e}. Reply again, following the format exactly."
                continue
            run.events.append(Event(run.calls, role, step, rnd, "ok", len(prompt), len(reply.text)))
            return value
        raise Stop("agent_error", f"{role} kept returning invalid output")

    def run(self, spec: Spec) -> Run:
        run = Run(spec.id)
        try:
            self._run(spec, run)
        except Stop as s:
            run.status, run.detail = s.status, s.detail
        return run

    def _run(self, spec: Spec, run: Run) -> None:
        lim = self.limits
        plan: Plan = self._ask(
            run, "planner", "-", 0, planner_prompt(spec.text, lim.max_steps), lambda t: parse_plan(t, lim.max_steps)
        )
        approved: dict[str, str] = {}
        for step in plan.steps:
            code = self._work_step(spec, step.id, run)
            run.steps[step.id] = "accepted" if code else "failed"
            if not code:  # fail fast: later steps would be wasted calls on a run that cannot pass
                raise Stop("step_failed", f"no approved code after {lim.max_rounds} rounds for: {step.id}")
            approved[step.id] = code
        ok, output = run_acceptance("\n\n".join(approved.values()) + "\n", spec.acceptance)
        run.acceptance_output = output
        if not ok:
            raise Stop("failed_acceptance", "the assembled code fails the acceptance tests")
        run.status = "passed"

    def _work_step(self, spec: Spec, step_id: str, run: Run) -> str | None:
        lim, feedback = self.limits, None
        for rnd in range(1, lim.max_rounds + 1):
            if rnd > 1:
                run.revision_rounds += 1
            art = self._ask(
                run,
                "worker",
                step_id,
                rnd,
                worker_prompt(spec.text, step_id, rnd, feedback),
                lambda t: parse_artifact(t, step_id, lim.max_code_chars),
            )
            problems = check_code(art.code, step_id)
            if problems:
                run.policy_violations += len(problems)
                run.events.append(Event(run.calls, "policy", step_id, rnd, "rejected: " + "; ".join(problems)))
                feedback = "The code was rejected before review: " + "; ".join(problems)
                continue
            review = self._ask(
                run, "reviewer", step_id, rnd, reviewer_prompt(spec.text, step_id, art.code), lambda t: parse_review(t, step_id)
            )
            if review.verdict == "approve":
                return art.code
            feedback = "; ".join(review.issues)
        return None


def run_acceptance(code: str, tests: str, timeout: float = ACCEPTANCE_TIMEOUT) -> tuple[bool, str]:
    """Run the hidden tests against the assembled module in a subprocess with a scrubbed environment and a timeout."""
    with tempfile.TemporaryDirectory(prefix="accept-") as tmp:
        root = Path(tmp)
        (root / "module.py").write_text(code, encoding="utf-8")
        (root / "test_acceptance.py").write_text(tests, encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8"}
        for name in ("SYSTEMROOT", "TEMP", "TMP"):  # needed to start Python on Windows; not secrets
            if name in os.environ:
                env[name] = os.environ[name]
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", "test_acceptance.py"]
        try:
            done = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, f"acceptance tests timed out after {timeout:.0f}s"
        return done.returncode == 0, (done.stdout + done.stderr).strip()[-2000:]

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .agents import AnthropicAgent
from .specs import SPECS
from .standins import SCENARIOS, run_scenario
from .supervisor import Limits, Run, Supervisor


def render_trace(run: Run) -> str:
    lines = [f"status: {run.status}" + (f" ({run.detail})" if run.detail else ""), f"steps: {run.steps}", ""]
    lines += ["| # | role | step | round | outcome |", "|---|---|---|---|---|"]
    lines += [f"| {e.n} | {e.role} | {e.step} | {e.round} | {e.outcome} |" for e in run.events]
    lines += [
        "",
        f"calls {run.calls}, revision rounds {run.revision_rounds}, policy violations {run.policy_violations}, "
        f"bad handoffs {run.bad_handoffs}, tokens {run.input_tokens}/{run.output_tokens}",
    ]
    return "\n".join(lines)


def render_table(rows: list[tuple[str, str, str, Run]]) -> str:
    out = [
        "| scenario | expected | got | match | calls | revisions | policy | bad handoffs |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, spec, exp, r in rows:
        out.append(
            f"| {name} ({spec}) | {exp} | {r.status} | {'yes' if r.status == exp else '**NO**'} | {r.calls} | "
            f"{r.revision_rounds} | {r.policy_violations} | {r.bad_handoffs} |"
        )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="orchestrator", description="Planner, worker and reviewer under a deterministic supervisor.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scenarios", help="list the scripted scenarios")
    r = sub.add_parser("run", help="run one spec")
    r.add_argument("--spec", choices=list(SPECS), default="textutil")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--scenario", choices=list(SCENARIOS))
    g.add_argument("--live", action="store_true", help="use Anthropic (needs ANTHROPIC_API_KEY)")
    r.add_argument("--model")
    r.add_argument("--json")
    e = sub.add_parser("eval", help="run every scripted scenario on every spec and compare with the expected status")
    e.add_argument("--md")
    e.add_argument("--json")
    a = p.parse_args(argv)

    if a.cmd == "scenarios":
        for s in SCENARIOS.values():
            print(f"{s.name:24} -> {s.expected:18} {s.what}")
        return 0
    if a.cmd == "run":
        run = run_scenario(a.scenario, a.spec) if a.scenario else Supervisor(AnthropicAgent(a.model), Limits()).run(SPECS[a.spec])
        print(render_trace(run))
        if a.json:
            Path(a.json).write_text(json.dumps(asdict(run), indent=2), encoding="utf-8")
        return {"passed": 0, "agent_error": 2}.get(run.status, 1)
    rows = [(s.name, spec, s.expected, run_scenario(s.name, spec)) for s in SCENARIOS.values() for spec in SPECS]
    table = render_table(rows)
    print(table)
    if a.md:
        Path(a.md).write_text("# Orchestrator scenarios (scripted agents)\n\n" + table + "\n", encoding="utf-8")
    if a.json:
        Path(a.json).write_text(
            json.dumps([{"scenario": n, "spec": s, "expected": x, **asdict(r)} for n, s, x, r in rows], indent=2),
            encoding="utf-8",
        )
    return 0 if all(r.status == exp for _, _, exp, r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())

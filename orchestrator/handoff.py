"""Typed handoffs. Whatever one agent says to the next is parsed and validated here; nothing else crosses the boundary.

An agent's reply is text. `parse_*` turns it into a small dataclass or raises HandoffError with a message the supervisor
can send back to the agent. An invalid reply never reaches the next agent.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,40}$")


class HandoffError(ValueError):
    pass


@dataclass(frozen=True)
class Step:
    id: str
    title: str


@dataclass(frozen=True)
class Plan:
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Artifact:
    step_id: str
    code: str


@dataclass(frozen=True)
class Review:
    step_id: str
    verdict: str  # "approve" | "revise"
    issues: tuple[str, ...]


def extract_json(text: str) -> dict:
    """The first JSON object in the text; models sometimes wrap it in prose or a code fence."""
    start = text.find("{")
    if start < 0:
        raise HandoffError("no JSON object found in the reply")
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as e:
        raise HandoffError(f"invalid JSON: {e.msg}") from e
    if not isinstance(value, dict):
        raise HandoffError("the reply must be a JSON object")
    return value


def parse_plan(text: str, max_steps: int) -> Plan:
    raw = extract_json(text).get("steps")
    if not isinstance(raw, list) or not raw:
        raise HandoffError('"steps" must be a non-empty list')
    if len(raw) > max_steps:
        raise HandoffError(f"the plan has {len(raw)} steps; the limit is {max_steps}")
    steps, seen = [], set()
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not IDENT.match(item["id"]):
            raise HandoffError('every step needs an "id" that is a lower-case identifier')
        if item["id"] in seen:
            raise HandoffError(f"duplicate step id: {item['id']}")
        seen.add(item["id"])
        steps.append(Step(item["id"], str(item.get("title", ""))[:200]))
    return Plan(tuple(steps))


def parse_artifact(text: str, step_id: str, max_chars: int) -> Artifact:
    d = extract_json(text)
    if d.get("step_id") != step_id:
        raise HandoffError(f'"step_id" must be "{step_id}"')
    code = d.get("code")
    if not isinstance(code, str) or not code.strip():
        raise HandoffError('"code" must be non-empty text')
    if len(code) > max_chars:
        raise HandoffError(f'"code" is longer than {max_chars} characters')
    return Artifact(step_id, code)


def parse_review(text: str, step_id: str) -> Review:
    d = extract_json(text)
    if d.get("step_id") != step_id:
        raise HandoffError(f'"step_id" must be "{step_id}"')
    if d.get("verdict") not in ("approve", "revise"):
        raise HandoffError('"verdict" must be "approve" or "revise"')
    issues = d.get("issues", [])
    if not isinstance(issues, list) or not all(isinstance(i, str) for i in issues):
        raise HandoffError('"issues" must be a list of strings')
    if d["verdict"] == "revise" and not issues:
        raise HandoffError('a "revise" verdict needs at least one issue')
    return Review(step_id, d["verdict"], tuple(i[:300] for i in issues[:10]))

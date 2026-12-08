import json

import pytest

from orchestrator.handoff import HandoffError, extract_json, parse_artifact, parse_plan, parse_review


def j(**kw):
    return json.dumps(kw)


def test_json_is_found_inside_prose_and_fences():
    assert extract_json('Here you go:\n```json\n{"a": 1}\n```\nThanks') == {"a": 1}


@pytest.mark.parametrize("text", ["no json here", "{broken", "[1, 2]", ""])
def test_not_an_object_is_a_handoff_error(text):
    with pytest.raises(HandoffError):
        extract_json(text)


def test_plan_ok_and_limits():
    assert [s.id for s in parse_plan(j(steps=[{"id": "a"}, {"id": "b_2", "title": "x"}]), 4).steps] == ["a", "b_2"]
    with pytest.raises(HandoffError, match="limit is 2"):
        parse_plan(j(steps=[{"id": "a"}, {"id": "b"}, {"id": "c"}]), 2)


@pytest.mark.parametrize(
    "steps", [[], "x", [{"id": "Bad Id"}], [{"id": "a"}, {"id": "a"}], [{"title": "no id"}], ["a"], [{"id": "../x"}]]
)
def test_bad_plans(steps):
    with pytest.raises(HandoffError):
        parse_plan(j(steps=steps), 4)


def test_artifact_ok_and_checks():
    assert parse_artifact(j(step_id="f", code="def f(): pass"), "f", 100).code == "def f(): pass"
    for bad in (
        j(step_id="g", code="x"),
        j(step_id="f", code=""),
        j(step_id="f", code=5),
        j(step_id="f", code="x" * 101),
        j(step_id="f"),
    ):
        with pytest.raises(HandoffError):
            parse_artifact(bad, "f", 100)


def test_review_ok_and_checks():
    r = parse_review(j(step_id="f", verdict="revise", issues=["a"]), "f")
    assert r.verdict == "revise" and r.issues == ("a",)
    assert parse_review(j(step_id="f", verdict="approve"), "f").issues == ()
    for bad in (
        j(step_id="f", verdict="maybe"),
        j(step_id="f", verdict="revise", issues=[]),
        j(step_id="f", verdict="approve", issues="x"),
        j(step_id="f", verdict="approve", issues=[1]),
        j(step_id="x", verdict="approve"),
    ):
        with pytest.raises(HandoffError):
            parse_review(bad, "f")

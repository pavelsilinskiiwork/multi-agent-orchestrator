import json

from orchestrator.__main__ import main


def test_scenarios_lists_all(capsys):
    assert main(["scenarios"]) == 0
    assert "rubber-stamp-reviewer" in capsys.readouterr().out


def test_run_passed_and_failed_exit_codes(capsys):
    assert main(["run", "--scenario", "happy"]) == 0
    assert main(["run", "--scenario", "stubborn-worker"]) == 1
    assert main(["run", "--scenario", "agent-down"]) == 2
    assert "status: step_failed" in capsys.readouterr().out


def test_eval_matches_every_expectation_and_writes_files(tmp_path, capsys):
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert main(["eval", "--md", str(md), "--json", str(js)]) == 0
    assert "**NO**" not in md.read_text()
    assert len(json.loads(js.read_text())) == 20


def test_live_without_a_key_is_an_agent_error(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["run", "--live"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out

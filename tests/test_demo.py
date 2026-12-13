import pytest

from genius_brain.demo import main


def test_demo_runs_and_verifies_chain(capsys: pytest.CaptureFixture[str]) -> None:
    assert main() == 0
    out = capsys.readouterr().out
    assert "chain verified: True" in out and "gear_change" in out

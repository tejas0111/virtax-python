"""python -m virtax: version and doctor."""

import virtax_flow
from virtax_flow.__main__ import doctor, main


def test_version(capsys):
    assert main(["version"]) == 0
    assert capsys.readouterr().out.strip() == virtax_flow.__version__


def test_doctor_on_the_fake(cluster, capsys):
    assert doctor(endpoint=cluster.endpoint, api_key="test") == 0
    out = capsys.readouterr().out
    assert cluster.endpoint in out
    assert "virtax-fake" in out
    assert "ctl-0" in out
    assert "everything the client needs answers" in out
    # The key is never printed.
    assert "Bearer" not in out
    assert "test" not in out


def test_doctor_reports_a_dead_api(capsys):
    assert doctor(endpoint="127.0.0.1:1", api_key="test", timeout=0.5) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "reach" in out.lower()


def test_doctor_reports_a_missing_api(monkeypatch, capsys):
    monkeypatch.delenv("VIRTAX_API", raising=False)
    assert doctor() == 1
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "VIRTAX_API" in out

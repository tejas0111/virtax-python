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


def test_bisect_cli_auto_plans_from_measured_costs(capsys, tmp_path):
    import json

    report = tmp_path / "bisect.json"
    assert main(["bisect", "examples/bisect-scenario.json", "--simulate", "--json", str(report)]) == 0
    out = capsys.readouterr().out
    assert "planner  " in out
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["first_bad"] == 6
    assert data["plan"]["strategy"] in ("linear", "segmented", "checkpointed")
    assert data["plan"]["costs"]["point"] >= 0
    assert data["plan"]["boundaries"][0] == 0
    assert data["plan"]["boundaries"][-1] == 8


def test_bisect_cli_honors_max_points(capsys, tmp_path):
    import json

    report = tmp_path / "bisect.json"
    assert main([
        "bisect", "examples/bisect-scenario.json", "--simulate",
        "--max-points", "2", "--json", str(report),
    ]) == 0
    capsys.readouterr()
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["first_bad"] == 6
    assert data["plan"]["max_points"] == 2
    assert len(data["checkpoints"]) <= 2


def test_bisect_cli_forces_checkpointed_strategy(capsys, tmp_path):
    import json

    report = tmp_path / "bisect.json"
    assert main([
        "bisect", "examples/bisect-scenario.json", "--simulate",
        "--strategy", "checkpointed", "--json", str(report),
    ]) == 0
    capsys.readouterr()
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["strategy"] == "checkpointed"
    assert data["plan"] is None
    assert len(data["checkpoints"]) == 9


def test_cli_requires_explicit_target_or_simulate(monkeypatch, capsys):
    from virtax_flow.__main__ import main

    monkeypatch.delenv("VIRTAX_API", raising=False)
    assert main(["bisect", "examples/bisect-scenario.json"]) == 2
    assert "no target" in capsys.readouterr().out
    assert main(["minimize", "examples/bisect-scenario.json"]) == 2
    assert "no target" in capsys.readouterr().out
    assert main(["lineage"]) == 2
    assert "no target" in capsys.readouterr().out


def test_cli_rejects_fake_build_without_simulate(monkeypatch, capsys, tmp_path):
    import json

    from virtax_flow.__main__ import main
    from virtax_flow.testing import control

    with control() as cluster:
        monkeypatch.setenv("VIRTAX_API_KEY", "test")
        report = tmp_path / "b.json"
        assert main(["bisect", "examples/bisect-scenario.json", "--api", cluster.endpoint]) == 2
        assert "virtax-fake" in capsys.readouterr().out
        # --simulate explicitly opts in to an already-running fake endpoint.
        status = main([
            "bisect", "examples/bisect-scenario.json", "--api", cluster.endpoint,
            "--simulate", "--json", str(report),
        ])
        assert status in (0, 1)
        out = capsys.readouterr().out
        assert "virtax-fake)" not in out.splitlines()[0]
        data = json.loads(report.read_text())
        assert data["backend"]["simulated"] is True
        assert data["backend"]["build"] == "virtax-fake"


def test_cli_simulate_records_backend(tmp_path, capsys):
    import json

    from virtax_flow.__main__ import main

    report = tmp_path / "b.json"
    assert main(["bisect", "examples/bisect-scenario.json", "--simulate", "--json", str(report)]) == 0
    capsys.readouterr()
    data = json.loads(report.read_text())
    assert data["backend"]["simulated"] is True
    assert data["backend"]["build"] == "virtax-fake"

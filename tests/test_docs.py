"""The documentation's examples, executed.

A block in README.md marked with `<!-- test: name -->` is run here, and the
whole tutorial is one program that must run. If an example stops working,
this fails - docs cannot drift from the code silently.
"""

from __future__ import annotations

import json
import pathlib
import re
import textwrap

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
TUTORIAL = (ROOT / "docs/TUTORIAL.md").read_text()


def test_fleet_fence_configs_are_valid_json_and_application_owned():
    guide = (ROOT / "docs/FLEET_CUT.md").read_text()
    configs = re.findall(r"```json\n(.*?)```", guide, re.S)
    assert len(configs) == 2
    for block in configs:
        config = json.loads(block)
        assert set(config) == {"quiesce", "resume", "hook_timeout_seconds"}
        assert config["hook_timeout_seconds"] == 4
        for action in ("quiesce", "resume"):
            assert len(config[action]) == 1
            assert f"/opt/orders/bin/fence-admin {action}" in config[action][0]
            assert '$VIRTAX_CUT' in config[action][0]
            assert "--participant-tokens" not in config[action][0]
            assert "$(cat" not in config[action][0]
    assert guide.count("Illustrative configuration only:") == 2
    assert "not a bundled executable" in guide
    rows = [line for line in guide.splitlines() if line.startswith("| **Fresh stack from ledger bytes**")]
    assert len(rows) == 2
    for row in rows:
        assert "read-only" not in row.lower()
        assert "attempt a fresh durable write" in row


def test_submission_includes_untested_release_security_boundary():
    submission = (ROOT / "SUBMISSION.md").read_text()
    for boundary in (
        "Latest tested server: virtax 0.1.27 / rules 15",
        "0.1.30 / rules 16", "security, restore and SDK changes",
        "unvalidated here", "capacity rules 16 fails closed",
        "Historical evidence is not deployment advice", "docs/UPGRADE_NOTES.md",
    ):
        assert boundary in submission


def marked(markdown: str, name: str) -> str:
    match = re.search(rf"<!-- test: {name} -->\s*```python\n(.*?)```", markdown, re.S)
    assert match is not None, f"no python block marked {name!r}"
    return match.group(1)


def python_blocks(markdown: str) -> list[str]:
    return re.findall(r"```python\n(.*?)```", markdown, re.S)


def test_the_readme_warm_vm_example(virtax_client, virtax_sandbox):
    namespace: dict = {}
    exec(compile(marked(README, "warm"), "README.md", "exec"), namespace)
    namespace["test_checkout"](virtax_client, virtax_sandbox)


def test_the_readme_branches_example():
    exec(compile(marked(README, "branches"), "README.md", "exec"), {})


def test_documented_rehashed_negative_control_preserves_original(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    guide = (ROOT / "docs/VERIFICATION.md").read_text()
    source = marked(guide, "semantic-negative-control")
    exec(compile(source, "docs/VERIFICATION.md:semantic-negative-control", "exec"), {})
    output = capsys.readouterr().out
    assert output.count("verifier exit: 0") == 2
    assert output.count("verifier exit: 1") == 1
    reason = "FAIL live-transaction-0127.json: next order not accepted"
    assert reason in output and reason in guide
    assert "FAIL SHA256SUMS" not in output
    assert "Original bundle unchanged; rehashed semantic mutation rejected." in output


def test_certification_example_ids_follow_point_validation():
    from virtax_flow.ids import point

    guide = (ROOT / "docs/CERTIFY.md").read_text()
    assert "pt_x1" not in guide and "pt-abc123" not in guide
    ids = re.findall(r"\bpnt_[a-zA-Z0-9]+\b", guide)
    assert len(ids) >= 6
    for point_id in ids:
        assert point(point_id) == point_id


def test_certification_success_recipe_runs_on_fake():
    guide = (ROOT / "docs/CERTIFY.md").read_text()
    exec(compile(marked(guide, "certify-success"), "docs/CERTIFY.md", "exec"), {})


def test_cli_reference_make_targets_exist(tmp_path):
    import subprocess

    guide = (ROOT / "docs/CLI_REFERENCE.md").read_text()
    targets = re.findall(r"^\| `make ([\w-]+)`", guide, re.M)
    assert set(targets) == {"check", "verify", "lint", "test"}
    # A developer's existing .venv must not hide dangling prerequisites that
    # make the documented dry-runs fail in a clean CI checkout. Copy only the
    # Makefile; no checks, installs or other heavy recipes should execute.
    (tmp_path / "Makefile").write_text((ROOT / "Makefile").read_text())
    for directory in (ROOT, tmp_path):
        for target in targets:
            result = subprocess.run(
                ["make", "-n", target], cwd=directory, capture_output=True, text=True,
            )
            assert result.returncode == 0, result.stderr
    assert sorted(path.name for path in tmp_path.iterdir()) == ["Makefile"]
    assert "make install" in guide
    assert "| **fleet-cut** |" in guide
    for flag in ("--journal", "--recover", "--cleanup-points", "--checkpoint-only"):
        assert flag in guide


def test_video_target_builds_promoted_pipeline():
    import subprocess

    result = subprocess.run(["make", "-n", "video"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "bash docs/demo/launch-film/build.sh"
    subprocess.run(["bash", "-n", ROOT / "docs/demo/launch-film/build.sh"], check=True)
    assert "Application readiness checklist" in README


def test_named_author_and_public_entry_points():
    credit = "Built by Tejas ([@tejas0111](https://github.com/tejas0111))"
    assert credit in README.split("## The recorded result", 1)[0]
    assert credit in README.split("## Authors and credits", 1)[1]
    for name in ("CONTRIBUTING.md", "SUBMISSION.md"):
        assert credit in (ROOT / name).read_text()
    assert 'authors = [{ name = "Tejas (@tejas0111)" }]' in (ROOT / "pyproject.toml").read_text()
    for text in (README, (ROOT / "SUBMISSION.md").read_text()):
        assert "https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4" in text
        assert "https://tejas0111.github.io/virtax-python/assets/launch-film.mp4" in text
        assert "https://tejas0111.github.io/virtax-python/proof-lab.html" in text
        assert "not live telemetry" in text
    assert len((ROOT / "SUBMISSION.md").read_text().splitlines()) <= 180


def test_integration_reference_uses_real_fence_api():
    guide = (ROOT / "docs/INTEGRATION.md").read_text()
    namespace: dict = {}
    exec(compile(marked(guide, "fence"), "docs/INTEGRATION.md", "exec"), namespace)
    assert namespace["fence"].admit().allowed
    assert "does not change a server's in-memory gate" in guide
    for path in (
        "examples/fleet_cut.py", "examples/transaction_fence.py",
        "examples/transaction_fleet.py", "scripts/live_fork_continue.py",
        "scripts/live_fleet_recovery.py",
    ):
        assert path in guide and (ROOT / path).is_file()


def test_the_tutorial_runs_as_one_program():
    source = "\n".join(python_blocks(TUTORIAL))
    namespace: dict = {}
    exec(compile(source, "docs/TUTORIAL.md", "exec"), namespace)
    # Its last block is a test; run it too.
    namespace["test_a_branch_cannot_change_production"]()


def test_live_proof_script_covers_every_workflow_artifact():
    import os
    import subprocess

    script = ROOT / "scripts/prove-live.sh"
    workflow = (ROOT / ".github/workflows/live.yml").read_text()
    body = script.read_text()
    artifacts = [
        "conformance.json", "benchmark.json", "differential.json",
        "bisect.json", "state-fidelity.json", "lineage.json",
        "schedules.json", "horizon.json", "guest-hooks.json", "fleet-cut.json",
        "transaction-live.json", "transaction-fleet.json",
    ]
    upload = workflow.split("name: real-cluster-evidence", 1)[1]
    assert re.findall(r"^ +([\w.-]+\.(?:json|txt))$", upload, re.M) == [*artifacts, "cluster-info.txt"]
    for name in artifacts:
        assert f"--json {name}" in workflow and f"--json {name}" in body, name
    for proof in (workflow, body):
        assert 'python scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json' in proof
        assert 'assert tx3["status"] == "consistent"' in proof
        assert 'python scripts/live_fleet_cut.py --api "$VIRTAX_API" --json fleet-cut.json' in proof
        assert 'assert fleet["backend"]["simulated"] is False' in proof
        assert 'assert fleet["status"] in ("consistent", "unavailable")' in proof
        assert 'if os.environ.get("VIRTAX_FLOW_GUEST_SERVICE_IMAGE"):' in proof
        assert 'assert fleet["status"] == "consistent"' in proof
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTAX_API", "VIRTAX_API_KEY")}
    result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "VIRTAX_API:" in result.stderr
    assert not any((ROOT / name).exists() for name in artifacts)


def test_live_guest_service_image_validation(tmp_path):
    import subprocess

    workflow = (ROOT / ".github/workflows/live.yml").read_text()
    start = workflow.index('          if [[ -n "$VIRTAX_FLOW_GUEST_SERVICE_IMAGE"')
    block = textwrap.dedent(workflow[start:workflow.index("          ./virtax-install up", start)])
    config = tmp_path / "cluster.toml"
    for image in ("", 'bad"image', "bad'image", "a\nb", "registry:5000/team/flow:1"):
        result = subprocess.run(
            ["bash", "-euc", block], env={"VIRTAX_FLOW_GUEST_SERVICE_IMAGE": image}, cwd=tmp_path,
        )
        if image.startswith("registry"):
            assert result.returncode == 0 and f'image = "{image}"' in config.read_text()
        else:
            assert (result.returncode != 0) == bool(image)
            assert not config.exists()


def test_live_guest_hooks_proof():
    workflow = (ROOT / ".github/workflows/live.yml").read_text()
    install = workflow.split("./virtax-install up", 1)[0]
    assert "${{ inputs.guest_service_image }}" in install
    assert "[[cluster.guest_services]]" in install
    assert 'name = "virtax-flow"' in install
    command = 'command = ["/usr/local/bin/python3", "/virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py"]'
    assert command in install and command in (ROOT / "docs/GUEST_SERVICE.md").read_text()
    assert 'hooks = ["before-capture", "after-start-from-point", "after-wake"]' in install
    proof = workflow.split("- name: Record cluster information", 1)[1]
    assert "VIRTAX_FLOW_GUEST_SERVICE_IMAGE: ${{ inputs.guest_service_image }}" in proof
    for body in (workflow, (ROOT / "scripts/prove-live.sh").read_text()):
        assert 'guest-hooks --api "$VIRTAX_API" --optional --json guest-hooks.json' in body
        assert re.search(
            r'if os.environ.get\("VIRTAX_FLOW_GUEST_SERVICE_IMAGE"\):\s+'
            r'assert hooks\["status"\] == "verified"[^\n]*\s+else:\s+'
            r'assert hooks\["status"\] in \("verified", "unavailable"\)', body,
        )
        assert 'assert hooks["backend"]["simulated"] is False' in body
        assert 'assert hooks["cleanup_ok"] is True' in body
        assert 'assert not hooks["moments"]' in body


def test_live_proofs_require_real_identical_state():
    for path in (".github/workflows/live.yml", "scripts/prove-live.sh"):
        body = (ROOT / path).read_text()
        command = "python -m virtax_flow state-fidelity --workload server --json state-fidelity.json\n"
        validation = body.split(command, 1)[1].split("python -m virtax_flow lineage", 1)[0]
        assert 'state = json.loads(Path("state-fidelity.json").read_text())' in validation
        assert 'assert state["diff"]["identical"] is True' in validation
        assert 'assert state["backend"]["simulated"] is False' in validation
        assert 'state["backend"]["build"] != "virtax-fake"' in validation
        assert 'assert state["cleanup_ok"] is True and state["cleanup_errors"] == []' in validation
        assert 'sock.get("port", 0)) == 18123' in validation
        assert '/var/lib/virtax-flow-fidelity/state' in validation


def test_live_proofs_require_real_bisect_finding():
    for path in (".github/workflows/live.yml", "scripts/prove-live.sh"):
        body = (ROOT / path).read_text()
        validation = body.split("--json bisect.json", 1)[1]
        assert 'bisect = json.loads(Path("bisect.json").read_text())' in validation, path
        for check in (
            'bisect["first_bad"] == 6', 'bisect["reproduced"] is True',
            'bisect["error"] is None', 'bisect.get("expectation_met", True) is True',
            'bisect["backend"]["simulated"] is False',
        ):
            assert f"assert {check}" in validation, path


def test_live_proofs_require_real_schedules_and_horizon_findings():
    for path in (".github/workflows/live.yml", "scripts/prove-live.sh"):
        body = (ROOT / path).read_text()
        for command, example in (("schedules", "schedules-lost-update"), ("horizon", "horizon-rollback")):
            prefix = f"python -m virtax_flow {command} "
            lines = [line.strip() for line in body.splitlines() if prefix in line]
            assert len(lines) == 1
            assert "--simulate" not in lines[0]
            assert f'{prefix}examples/{example}.json --api "$VIRTAX_API" --json {command}.json' in lines[0]
            assert f'{command} = json.loads(Path("{command}.json").read_text())' in body
        assert body.count('test "$rc" -eq 1') == 2
        for check in (
            'schedules["status"] == "violation"', 'schedules["total_legal"] == 6',
            'schedules["pass_count"] == 2', 'schedules["fail_count"] == 4',
            'schedules["witness"] is not None', 'schedules["swap"] is not None',
            'horizon["status"] == "rollback-window"', 'horizon["first_rollback_failure"] == 2',
            'horizon["recovery_boundary"] == 3', 'report["cleanup_ok"] is True',
            'backend["simulated"] is False',
        ):
            assert f"assert {check}" in body, path
        assert "for report in (schedules, horizon):" in body


def test_cluster_credentials_gate_tests_reports_and_uploads():
    body = (ROOT / ".github/workflows/cluster.yml").read_text()
    steps = body.split("id: credentials", 1)[1].split("\n      - ")[1:]
    assert len(steps) == 5
    for step in steps:
        assert re.search(r"if: .*steps.credentials.outcome == 'success'", step)
    check = (ROOT / "scripts/check.sh").read_text()
    assert "activate; fi\nunset VIRTAX_API VIRTAX_API_KEY VIRTAX_CA" in check


def test_live_install_workflow_checks_kvm_kernel_and_example_addresses():
    body = (ROOT / ".github/workflows/live.yml").read_text()
    assert 'test -e /dev/kvm' in body and 'test -w /dev/kvm' in body
    assert '6.17' in body
    for escaped in (r"192\.0\.2\.10", r"203\.0\.113\.10"):
        assert escaped in body, f"starter example address {escaped} not replaced"
    assert 'mode=remote' in body
    assert "One runner label" in body
    assert "::error::cluster did not become ready" in body.split("done", 1)[1]


def test_live_cluster_info_uses_connected_sdk_in_both_modes():
    body = (ROOT / ".github/workflows/live.yml").read_text()
    assert "vx cluster version" not in body and "vx version" not in body
    info = body.split("python - <<'PY' > cluster-info.txt", 1)[1].split("\n          PY", 1)[0]
    compile(textwrap.dedent(info), "cluster-info", "exec")
    for needle in (
        "with virtax_flow.connect() as client:", "client.cluster.version()", "client.cluster.nodes()",
        "version.build", "version.rules", "len(nodes.members)",
    ):
        assert needle in info


def test_live_workflow_shell_blocks_are_valid_bash():
    import subprocess

    body = (ROOT / ".github/workflows/live.yml").read_text()
    scripts: list[list[str]] = []
    active: list[str] | None = None
    indent = 0
    for line in body.splitlines():
        if line.strip() == "run: |":
            if active is not None and any(active):
                scripts.append(active)
            indent = len(line) - len(line.lstrip())
            active = []
            continue
        if active is None:
            continue
        if line.strip() == "" or len(line) - len(line.lstrip()) > indent:
            active.append(line[indent + 2 :] if len(line) > indent + 2 else "")
        else:
            if any(active):
                scripts.append(active)
            active = None
    if active is not None and any(active):
        scripts.append(active)
    assert len(scripts) >= 5
    for block in scripts:
        script = "\n".join(block)
        result = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert not result.stderr
    for name in ("prove-live.sh", "check.sh"):
        subprocess.run(["bash", "-n", ROOT / "scripts" / name], check=True)


def test_live_install_handles_firewalls_ufw_and_fedora():
    body = (ROOT / ".github/workflows/live.yml").read_text()
    for needle in (
        "install-virtax-install.sh", "systemctl start sshd", "ufw allow 7400/tcp",
        "firewall-cmd --reload", "if-no-files-found: warn",
        "VIRTAX_API_KEY<<VIRTAX_ENV_EOF",
    ):
        assert needle in body, needle
    assert "| jq " not in body

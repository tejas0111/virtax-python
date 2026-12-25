"""The documentation's examples, executed.

A block in README.md marked with `<!-- test: name -->` is run here, and the
whole tutorial is one program that must run. If an example stops working,
this fails - docs cannot drift from the code silently.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
TUTORIAL = (ROOT / "docs/TUTORIAL.md").read_text()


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
    ]
    for name in artifacts:
        assert name in workflow and name in body, name
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTAX_API", "VIRTAX_API_KEY")}
    result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "VIRTAX_API:" in result.stderr
    assert not any((ROOT / name).exists() for name in artifacts)


def test_live_install_workflow_checks_kvm_kernel_and_example_addresses():
    body = (ROOT / ".github/workflows/live.yml").read_text()
    assert 'test -e /dev/kvm' in body and 'test -w /dev/kvm' in body
    assert '6.17' in body
    for escaped in (r"192\.0\.2\.10", r"203\.0\.113\.10"):
        assert escaped in body, f"starter example address {escaped} not replaced"
    assert 'mode=remote' in body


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


def test_live_install_handles_firewalls_ufw_and_fedora():
    body = (ROOT / ".github/workflows/live.yml").read_text()
    for needle in (
        "install-virtax-install.sh", "systemctl start sshd", "ufw allow 7400/tcp",
        "firewall-cmd --reload", "vx cluster version", "if-no-files-found: warn",
        "VIRTAX_API_KEY<<VIRTAX_ENV_EOF",
    ):
        assert needle in body, needle
    assert "| jq " not in body

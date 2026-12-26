"""Offline release checks. The package CI job installs the PEP 517 build requirements."""

import os
import shutil
import subprocess
import sys
import tarfile
from configparser import ConfigParser
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_release_artifacts(tmp_path: Path) -> None:
    # Editable installs can leave build dependencies only in pip's isolated environment.
    try:
        backend_major = int(version("setuptools").split(".")[0])
    except PackageNotFoundError:
        backend_major = 0
    if backend_major < 77:
        pytest.skip("Packaging checks require setuptools>=77 and wheel")

    # Keep egg-info and build outputs out of the checkout. Include demo files so a
    # regression in the manifest's exclusions is visible in the resulting archive.
    source = shutil.copytree(
        ROOT,
        tmp_path / "source",
        ignore=shutil.ignore_patterns(
            ".git", ".venv", ".*_cache", ".hypothesis", "__pycache__", "*.egg-info", "build", "dist"
        ),
    )
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from setuptools import build_meta; "
            "build_meta.build_sdist('dist'); build_meta.build_wheel('dist')",
        ],
        cwd=source,
        check=True,
    )
    dist = source / "dist"
    (sdist,) = dist.glob("*.tar.gz")
    (wheel,) = dist.glob("*.whl")
    with tarfile.open(sdist) as archive:
        names = {name.partition("/")[2] for name in archive.getnames()}
        assert {
            "README.md",
            "LICENSE",
            "pyproject.toml",
            "guest/state_agent.py",
            "guest/virtax-flow-guest.Dockerfile",
            "examples/bisect-scenario.json",
            "examples/schedules-lost-update.json",
            "examples/horizon-rollback.json",
            "examples/capacity-fleet.json",
            "site/assets/trace.json",
            ".github/workflows/live.yml",
        } <= names
        assert not any(name.startswith("docs/demo/") or name.endswith(".mp4") for name in names)

    site = tmp_path / "site"
    with ZipFile(wheel) as package:
        names = set(package.namelist())
        assert {
            "virtax_flow/py.typed",
            "virtax_flow/_agent/state_agent.py",
            "virtax_flow/_agent/fleet_writer.py",
        } <= names
        stubs = (source / "src/virtax_flow/_pb").rglob("*_pb2*.py")
        assert {stub.relative_to(source / "src").as_posix() for stub in stubs} <= names
        assert not any(".venv" in Path(name).parts or name.endswith(".mp4") for name in names)
        (metadata,) = [name for name in names if name.endswith(".dist-info/entry_points.txt")]
        entries = ConfigParser()
        entries.read_string(package.read(metadata).decode())
        assert entries["console_scripts"]["virtax-flow"] == "virtax_flow.__main__:main"
        assert entries["pytest11"]["virtax"] == "virtax_flow.testing.pytest_plugin"
        package.extractall(site)

    # Keep runtime dependencies available, but ensure the editable install cannot
    # silently satisfy imports if the wheel is incomplete.
    env = {**os.environ, "PYTHONPATH": str(site)}
    probe = """
from importlib.resources import files
from pathlib import Path
import virtax_flow
from virtax_flow._pb.virtax.machine import machine_pb2, machine_pb2_grpc

assert Path(virtax_flow.__file__).parent == Path.cwd() / 'site/virtax_flow'
agent = files('virtax_flow').joinpath('_agent/state_agent.py')
assert agent.read_bytes() == Path('source/src/virtax_flow/_agent/state_agent.py').read_bytes()
from virtax_flow.fleet_live import _writer_source
writer = files('virtax_flow').joinpath('_agent/fleet_writer.py')
assert writer.read_bytes() == Path('source/guest/fleet_writer.py').read_bytes()
assert _writer_source(Path('/nonexistent-repo')) == writer.read_bytes()
"""
    subprocess.run([sys.executable, "-c", probe], cwd=tmp_path, env=env, check=True)
    cli_version = subprocess.check_output(
        [sys.executable, "-m", "virtax_flow", "version"], cwd=tmp_path, env=env, text=True
    )
    assert cli_version.strip() == wheel.name.split("-")[1]

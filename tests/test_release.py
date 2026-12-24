"""Checks that keep the release consistent with itself."""

import pathlib
import re

import virtax_flow
import virtax_flow._version

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_the_version_agrees_everywhere():
    declared = re.search(
        r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M
    )
    assert declared is not None
    assert virtax_flow.__version__ == declared.group(1)
    assert virtax_flow._version.__version__ == virtax_flow.__version__


def test_every_public_name_exists_and_is_listed_once():
    assert len(virtax_flow.__all__) == len(set(virtax_flow.__all__))
    for name in virtax_flow.__all__:
        assert hasattr(virtax_flow, name), name

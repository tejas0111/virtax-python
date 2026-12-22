"""Checks that keep the release consistent with itself."""

import pathlib
import re

import virtax
import virtax._version

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_the_version_agrees_everywhere():
    declared = re.search(
        r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M
    )
    assert declared is not None
    assert virtax.__version__ == declared.group(1)
    assert virtax._version.__version__ == virtax.__version__


def test_every_public_name_exists_and_is_listed_once():
    assert len(virtax.__all__) == len(set(virtax.__all__))
    for name in virtax.__all__:
        assert hasattr(virtax, name), name

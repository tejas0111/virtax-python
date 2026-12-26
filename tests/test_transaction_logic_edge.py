"""Pure transaction ledger parsing edge cases."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("module_name", ["transaction_tier", "transaction_workload"])
def test_parse_ledger_accepts_empty_and_contiguous_records(tmp_path: Path, module_name: str) -> None:
    module = _load(module_name, f"guest/{module_name}.py")
    ledger = tmp_path / "ledger"
    assert module.parse_ledger(ledger) == []
    ledger.write_text("1\n2\n3\n")
    assert module.parse_ledger(ledger) == [1, 2, 3]


@pytest.mark.parametrize("module_name", ["transaction_tier", "transaction_workload"])
@pytest.mark.parametrize("content", ["1\n2", "1\n3\n", "1\nnot-int\n"])
def test_parse_ledger_rejects_torn_or_invalid_records(
    tmp_path: Path, module_name: str, content: str
) -> None:
    module = _load(module_name, f"guest/{module_name}.py")
    ledger = tmp_path / "ledger"
    ledger.write_text(content)
    with pytest.raises(ValueError):
        module.parse_ledger(ledger)

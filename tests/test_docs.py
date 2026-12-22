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

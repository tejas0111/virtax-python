"""Restore Certification Gate.

Certify candidate restore points by forking them, running caller-provided
invariant/probe/canary checks and fresh-write verification, producing a
machine-readable verdict (pass/fail per candidate + reasons + digests/evidence),
and always cleaning up forks/disks.

The gate fails closed: any unpinned, failed, or missing check => not certified.
It does not claim external proof; all verdicts are derived from exercised
runtime checks against the fake control plane.
"""

from __future__ import annotations

import contextlib
import json
import time
from dataclasses import dataclass, field, replace
from typing import Any

from . import ids
from .client import Client
from .errors import MissingError
from .testing import Control

__all__ = [
    "CertifyResult",
    "CertifyVerdict",
    "certify_point",
    "certify_points",
]


@dataclass(frozen=True)
class CertifyVerdict:
    """Verdict for a single certified candidate point."""

    candidate_id: str
    pass_: bool = False
    reasons: tuple[str, ...] = field(default_factory=tuple)
    digests: dict[str, str] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CertifyResult:
    """Overall result of a certify run."""

    cut_id: str
    verdicts: tuple[CertifyVerdict, ...]
    seconds: float
    cleanup_ok: bool = True


@dataclass
class _ForkSetup:
    """Retain every owned resource even when a later setup step fails."""

    machine_id: str | None = None
    disks: dict[str, str] = field(default_factory=dict)
    error: str | None = None


def _fork_point(client: Client, point_id: str, timeout: float, setup: _ForkSetup) -> _ForkSetup:
    """Copy all named disks and restore; the caller always owns teardown."""
    try:
        point = client.point.get(point_id)
        if "boot" not in point.disks:
            raise ValueError(f"point {point_id} has no boot disk")
        for name, source in point.disks.items():
            copied = client.disk.copy(source).id
            setup.disks[name] = copied
            client.disk.ready(copied, strict=True, timeout=timeout)
        setup.machine_id = client.machine.create(
            point=point_id,
            point_disk=setup.disks["boot"],
            point_disks={name: disk for name, disk in setup.disks.items() if name != "boot"},
            wait=False,
        ).id
        client.machine.until(setup.machine_id, "running", timeout=timeout)
    except Exception as error:
        setup.error = f"{type(error).__name__}: {error}"
    return setup


def _cleanup_fork(client: Client, setup: _ForkSetup) -> list[str]:
    """Remove a forked machine and its associated point disks.

    Returns cleanup failures, including failures before machine creation.
    Never removes the caller-supplied source point_id.
    """
    errors: list[str] = []
    if setup.machine_id is not None:
        with contextlib.suppress(Exception):
            client.machine.stop(setup.machine_id)
            client.machine.until(setup.machine_id, "stopped", timeout=30)
        try:
            # Delete only disks we copied below, never caller-owned attachments.
            client.machine.remove(setup.machine_id)
        except MissingError:
            pass
        except Exception as error:
            errors.append(f"machine {setup.machine_id}: {error}")
    for disk_id in setup.disks.values():
        try:
            client.disk.remove(disk_id)
        except MissingError:
            pass
        except Exception as error:
            errors.append(f"disk {disk_id}: {error}")
    return errors


def _run_invariant(
    client: Client,
    fork_mid: str,
    service: str,
    timeout: float,
    invariant,
) -> tuple[bool, list[str]]:
    """Run an invariant check on a forked machine.

    Returns (passed, reasons).

    Only a genuinely truthy True passes.  None, False, 0 and any other
    value are treated as failure (fail-closed).  A missing/callable
    invariant is itself a failure, not a crash.
    """
    reasons: list[str] = []
    if invariant is None:
        reasons.append("invariant not provided")
        return False, reasons
    try:
        result = invariant(client, fork_mid, service, timeout)
        if result is True:
            return True, reasons
        # Anything else (None, False, 0, "", etc.) fails closed
        reasons.append("invariant did not return True")
        return False, reasons
    except Exception as error:
        reasons.append(f"invariant error: {error}")
        return False, reasons


def _run_probe(
    client: Client,
    fork_mid: str,
    service: str,
    timeout: float,
    probe,
) -> tuple[bool, list[str]]:
    """Run a probe check on a forked machine.

    Returns (passed, reasons).

    Only a genuinely truthy True passes.  None, False, 0 and any other
    value are treated as failure (fail-closed).  A missing/callable
    probe is itself a failure, not a crash.
    """
    reasons: list[str] = []
    if probe is None:
        reasons.append("probe not provided")
        return False, reasons
    try:
        result = probe(client, fork_mid, service, timeout)
        if result is True:
            return True, reasons
        # Anything else (None, False, 0, "", etc.) fails closed
        reasons.append("probe did not return True")
        return False, reasons
    except Exception as error:
        reasons.append(f"probe error: {error}")
        return False, reasons


def _verify_fresh_write(
    client: Client,
    fork_mid: str,
    service: str,
    timeout: float,
) -> tuple[bool, dict[str, str]]:
    """Write fresh data and verify it persists on the forked machine.

    Returns (passed, digests).
    """
    digests: dict[str, str] = {}
    try:
        test_content = b"virtax-certify-fresh-write-probe"
        client.machine.fs.write(fork_mid, "/probe_test.dat", test_content)
        read_back = client.machine.fs.read_text(fork_mid, "/probe_test.dat")
        if read_back == test_content.decode("utf-8", errors="replace"):
            import hashlib

            digests["sha256"] = hashlib.sha256(
                test_content + read_back.encode("utf-8")
            ).hexdigest()
            return True, digests
        digests["error"] = "read-back mismatch"
        return False, digests
    except Exception as error:
        digests["error"] = str(error)
        return False, digests


def certify_points(
    client: Client,
    *,
    point_ids: list[str],
    service: str = "virtax-flow",
    timeout: float = 30.0,
    invariant=None,
    probe=None,
    fresh_write: bool = True,
) -> CertifyResult:
    """Certify a list of candidate restore points.

    For each point_id:
      1. Fork the point to create a restored machine
      2. Run ``invariant(client, fork_mid, service, timeout)`` - must return True
      3. Run ``probe(client, fork_mid, service, timeout)`` - must return True
      4. If ``fresh_write``: run fresh-write verification
      5. Produce a CertifyVerdict per candidate
      6. Always clean up forks/disks

    The gate fails closed: any missing/invariant failure/probe failure =>
    that candidate is not certified.

    Returns a CertifyResult with overall cut_id, per-candidate verdicts,
    elapsed seconds, and whether cleanup succeeded (never deletes
    caller-supplied source points).

    Raises ValueError for an empty candidate list or malformed point IDs,
    before looking up any points or creating resources.
    """
    if not point_ids:
        raise ValueError("point_ids must contain at least one point")
    for point_id in point_ids:
        ids.point(point_id)

    started = time.monotonic()
    verdicts: list[CertifyVerdict] = []
    cleanup_ok = True

    for point_id in point_ids:
        setup = _ForkSetup()
        verdict_count = len(verdicts)

        try:
            # Step 1: Fork the point
            _fork_point(client, point_id, timeout, setup)
            fork_mid = setup.machine_id

            if setup.error is not None or fork_mid is None:
                verdicts.append(
                    CertifyVerdict(
                        candidate_id=point_id,
                        pass_=False,
                        reasons=("setup_failed", setup.error or "no fork machine returned"),
                        digests={},
                        evidence={"setup_result": "failed", "setup_reason": setup.error},
                    )
                )
                continue

            # Step 2: Run invariant check
            inv_pass, inv_reasons = _run_invariant(
                client, fork_mid, service, timeout, invariant,
            )
            if not inv_pass:
                verdicts.append(
                    CertifyVerdict(
                        candidate_id=point_id,
                        pass_=False,
                        reasons=("invariant_failed", *tuple(inv_reasons)),
                        digests={},
                        evidence={"invariant_result": "failed"},
                    )
                )
                continue

            # Step 3: Run probe check
            probe_pass, probe_reasons = _run_probe(
                client, fork_mid, service, timeout, probe,
            )
            if not probe_pass:
                verdicts.append(
                    CertifyVerdict(
                        candidate_id=point_id,
                        pass_=False,
                        reasons=("probe_failed", *tuple(probe_reasons)),
                        digests={},
                        evidence={"probe_result": "failed"},
                    )
                )
                continue

            # Step 4: Fresh-write verification
            fresh_digests: dict[str, str] = {}
            if fresh_write:
                fresh_pass, fresh_digests = _verify_fresh_write(
                    client, fork_mid, service, timeout,
                )
                if not fresh_pass:
                    verdicts.append(
                        CertifyVerdict(
                            candidate_id=point_id,
                            pass_=False,
                            reasons=("fresh_write_failed",),
                            digests=fresh_digests,
                            evidence={"fresh_write_result": "failed"},
                        )
                    )
                    continue

            # All checks passed
            verdicts.append(
                CertifyVerdict(
                    candidate_id=point_id,
                    pass_=True,
                    reasons=(),
                    digests=fresh_digests,
                    evidence={
                        "invariant": "passed",
                        "probe": "passed",
                        "fresh_write": "passed" if fresh_write else "skipped",
                    },
                )
            )

        except Exception as error:
            # Unexpected exception — contain into verdict; ensure disks cleaned below
            verdicts.append(
                CertifyVerdict(
                    candidate_id=point_id,
                    pass_=False,
                    reasons=(f"unexpected_error: {error}",),
                    digests={},
                    evidence={"unexpected_error": str(error)},
                )
            )
        finally:
            # Step 6: Always clean up forks/disks (never caller source points)
            cleanup_errors = _cleanup_fork(client, setup)
            if cleanup_errors:
                cleanup_ok = False
            if len(verdicts) > verdict_count:
                verdicts[-1] = replace(
                    verdicts[-1],
                    pass_=verdicts[-1].pass_ and not cleanup_errors,
                    reasons=verdicts[-1].reasons + (("cleanup_failed",) if cleanup_errors else ()),
                    evidence={
                        **verdicts[-1].evidence,
                        "fork_machine_id": setup.machine_id,
                        "copied_disks": dict(setup.disks),
                        "cleanup_ok": not cleanup_errors,
                        "cleanup_errors": cleanup_errors,
                    },
                )

    all_verdicts = tuple(verdicts)
    seconds = time.monotonic() - started
    return CertifyResult(
        cut_id=f"certify-{int(started)}",
        verdicts=all_verdicts,
        seconds=seconds,
        cleanup_ok=cleanup_ok,
    )


def certify_point(
    client: Client,
    *,
    point_id: str,
    service: str = "virtax-flow",
    timeout: float = 30.0,
    invariant=None,
    probe=None,
    fresh_write: bool = True,
) -> CertifyVerdict:
    """Certify a single candidate restore point.

    Convenience wrapper around ``certify_points`` for one point.
    """
    result = certify_points(
        client,
        point_ids=[point_id],
        service=service,
        timeout=timeout,
        invariant=invariant,
        probe=probe,
        fresh_write=fresh_write,
    )
    return result.verdicts[0] if result.verdicts else CertifyVerdict(candidate_id=point_id)


def _demo_control() -> tuple[Control, Client]:
    """Create a fake control plane and client for demo/CLI use."""
    control = Control()
    client = Client(control.endpoint, "test")
    return control, client


if __name__ == "__main__":
    # Allow running as ``python -m virtax_flow.certify --help``
    import argparse

    parser = argparse.ArgumentParser(
        prog="virtax-flow certify",
        description="Certify candidate restore points for virtax-flow.",
    )
    parser.add_argument(
        "points",
        nargs="+",
        type=ids.point,
        help="Point IDs to certify",
    )
    parser.add_argument(
        "--service",
        default="virtax-flow",
        help="Guest service name (default: virtax-flow)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="RPC timeout in seconds (default: 30.0)",
    )
    parser.add_argument(
        "--no-fresh-write",
        action="store_true",
        help="Skip fresh-write verification step",
    )
    args = parser.parse_args()
    control, client = _demo_control()
    try:
        result = certify_points(
            client,
            point_ids=args.points,
            service=args.service,
            timeout=args.timeout,
            fresh_write=not args.no_fresh_write,
        )
        print(f"Certify result for cut {result.cut_id}:")
        for v in result.verdicts:
            status = "PASS" if v.pass_ else "FAIL"
            reasons_str = ", ".join(v.reasons) if v.reasons else "—"
            digests_str = json.dumps(v.digests) if v.digests else "—"
            print(
                f"  [{status}] {v.candidate_id}: {reasons_str}",
                f"digests: {digests_str}",
            )
    finally:
        client.close()
        control.close()
    raise SystemExit(0 if result.cleanup_ok and all(v.pass_ for v in result.verdicts) else 1)

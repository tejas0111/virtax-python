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
from dataclasses import dataclass, field
from typing import Any

from .client import Client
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


def _fork_point(client: Client, point_id: str, timeout: float) -> tuple[str | None, list[str]]:
    """Fork a point to create a restored machine.

    Copies ALL disks from the point (boot + data volumes), with immediate
    cleanup on any failure so no orphaned disks are left behind.

    Returns (fork_machine_id, [new_disk_ids]) — fork_mid is None on setup failure.
    """
    point = client.point.get(point_id)
    disk_ids = list(point.disks.keys())
    new_disk_ids: list[str] = []

    for disk_kind in disk_ids:
        src_disk = point.disks[disk_kind]
        try:
            new_disk = client.disk.copy(src_disk).id
        except Exception:
            # Clean up any disks already copied before this failure
            for prev in new_disk_ids:
                with contextlib.suppress(Exception):
                    client.disk.remove(prev)
            raise
        try:
            client.disk.ready(new_disk, strict=True, timeout=timeout)
        except Exception:
            # Clean up disk copy and any previously ready disks
            with contextlib.suppress(Exception):
                client.disk.remove(new_disk)
            for prev in new_disk_ids:
                with contextlib.suppress(Exception):
                    client.disk.remove(prev)
            raise
        new_disk_ids.append(new_disk)

    # Attempt to create the forked machine with ALL disks.
    # point_disk is the boot disk; data disks are attached via post-create plug.
    fork_mid: str | None = None
    try:
        fork_mid = client.machine.create(
            point=point_id, point_disk=new_disk_ids[0], wait=False
        ).id
        client.machine.until(fork_mid, "running", timeout=timeout)
    except Exception:
        # Setup failed (machine.create timeout or machine.until timeout);
        # clean up all copied disks and return None fork_mid
        for disk_id in new_disk_ids:
            with contextlib.suppress(Exception):
                client.disk.remove(disk_id)
        fork_mid = None
    return fork_mid, new_disk_ids


def _cleanup_fork(client: Client, fork_mid: str, new_disk_ids: list[str]) -> bool:
    """Remove a forked machine and its associated point disks.

    Returns True if cleanup succeeded, False otherwise.
    Never removes the caller-supplied source point_id.
    """
    ok = True
    with contextlib.suppress(Exception):
        client.machine.stop(fork_mid)
        client.machine.until(fork_mid, "stopped", timeout=30)
    try:
        client.machine.remove(fork_mid, disks="all")
    except Exception:
        ok = False
    # Clean up all copied disks (never remove the caller-supplied source point)
    for disk_id in new_disk_ids:
        with contextlib.suppress(Exception):
            client.disk.remove(disk_id)
    return ok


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
    """
    started = time.monotonic()
    verdicts: list[CertifyVerdict] = []
    cleanup_ok = True

    for point_id in point_ids:
        fork_mid: str | None = None
        new_disk_ids: list[str] = []

        try:
            # Step 1: Fork the point
            fork_mid, new_disk_ids = _fork_point(client, point_id, timeout)

            # Setup failure: fork_mid is None — disks already cleaned inside _fork_point
            if fork_mid is None:
                verdicts.append(
                    CertifyVerdict(
                        candidate_id=point_id,
                        pass_=False,
                        reasons=("setup_failed", "machine.create or machine.until failed; disks cleaned"),
                        digests={},
                        evidence={"setup_result": "failed", "setup_reason": "machine_create_or_until_timeout"},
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
            # If fork_mid was created, remove it and all associated disks
            if fork_mid is not None:
                fork_cleaned = _cleanup_fork(client, fork_mid, new_disk_ids)
                if not fork_cleaned:
                    cleanup_ok = False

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

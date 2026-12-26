"""Write Fleet Cut evidence only from an explicitly selected real cluster."""

import argparse
import json
import os
import sys
from pathlib import Path

import virtax_flow
from virtax_flow.fleet import validate_options
from virtax_flow.fleet_live import run_fleet_cut_proof


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--image", default="python:3.13-slim")
    parser.add_argument("--service", default="virtax-flow")
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument(
        "--no-workload",
        action="store_true",
        help="only verify the sync protocol; skip writers and restore checks",
    )
    args = parser.parse_args()
    if not (args.api or "").strip():
        parser.error("provide --api or set VIRTAX_API")
    try:
        validate_options(args.service, args.timeout)
        with virtax_flow.connect(args.api, args.api_key, timeout=args.timeout) as client:
            build = client.cluster.version().build
            if not build or build == "virtax-fake":
                parser.error("expected a real cluster build")
            result = run_fleet_cut_proof(
                client,
                image=args.image,
                service=args.service,
                timeout=args.timeout,
                workload=not args.no_workload,
            )
        if result["backend"]["simulated"] or not result["backend"]["build"]:
            parser.error("could not verify real backend")
        args.json.write_text(json.dumps(result, indent=2) + "\n")
    except Exception as error:
        print(f"fleet-cut: {error}", file=sys.stderr)
        return 2
    print(f"fleet-cut {result['status']}  {len(result['points'])} points", result.get("note", ""))
    for message in result["errors"] + result["cleanup_errors"]:
        print(message, file=sys.stderr)
    return 0 if result["status"] in ("consistent", "unavailable") else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Generate MANIFEST.json for virtax-flow evidence bundles."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle_dir", help="Bundle directory path")
    parser.add_argument("--build", required=True, help="Build hash")
    parser.add_argument("--rules", type=int, required=True, help="Rules version")
    parser.add_argument("--guest-image", required=True, help="Guest image tag")
    args = parser.parse_args()

    bundle = Path(args.bundle_dir).resolve()
    repo_root = bundle.parents[1]  # assume bundle is under repo root

    # Compute directory relative to repo root
    try:
        directory = bundle.relative_to(repo_root)
    except ValueError:
        directory = str(bundle)

    # Compute dockerfile sha256
    dockerfile_path = repo_root / "guest" / "virtax-flow-guest.Dockerfile"
    if dockerfile_path.is_file():
        dockerfile_sha256 = sha256_file(dockerfile_path)
    else:
        dockerfile_sha256 = ""

    # Collect files: every file in bundle except MANIFEST*
    files = {}
    for path in sorted(bundle.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith("MANIFEST"):
            continue
        files[path.name] = sha256_file(path)

    manifest = {
        "schema": "virtax-flow-evidence-manifest-v1",
        "directory": str(directory),
        "build": args.build,
        "rules": args.rules,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "guest_image": args.guest_image,
        "dockerfile": {
            "path": "guest/virtax-flow-guest.Dockerfile",
            "sha256": dockerfile_sha256,
        },
        "verifier_note": "SHA-256 digests of the evidence reports, raw proof log, and cluster metadata. Verifies integrity and internal consistency only; it is not an external signature or attestation. The operator can regenerate this manifest after a run.",
        "files": files,
    }

    manifest_path = bundle / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {manifest_path}")


if __name__ == "__main__":
    main()
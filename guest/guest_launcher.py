"""Start the mounted service using the OCI machine's Python interpreter."""

import os
import runpy
import sys
from pathlib import Path


def service_packages() -> Path:
    override = os.environ.get("VIRTAX_FLOW_SERVICE_ROOT")
    roots = [Path(override)] if override else Path(__file__).resolve().parents
    for root in roots:
        for packages in root.glob("usr/local/lib/python*/site-packages"):
            if (packages / "virtax_flow/__init__.py").is_file():
                return packages
        # Do not fall back to a machine installation outside the service mount.
        if root.parent.parts[-2:] == ("virtax", "services"):
            break
    raise SystemExit("virtax_flow missing from service image site-packages")


if __name__ == "__main__":
    sys.path.insert(0, str(service_packages()))
    # Init supplies the socket alone; also accept an explicit CLI subcommand.
    if sys.argv[1:2] != ["guest-service"]:
        sys.argv.insert(1, "guest-service")
    runpy.run_module("virtax_flow.__main__", run_name="__main__")

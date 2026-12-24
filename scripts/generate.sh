#!/usr/bin/env bash
# Regenerate the Python stubs from the vendored protos.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m grpc_tools.protoc -I proto \
  --python_out=src/virtax/_pb --grpc_python_out=src/virtax/_pb --pyi_out=src/virtax/_pb \
  $(find proto -name '*.proto' | sort)
# Generated modules import each other as `virtax.*`; they live under `virtax._pb`.
grep -rl '^from virtax\.\|^import virtax_flow\.' src/virtax/_pb | xargs -r sed -i -E \
  's/^from virtax\./from virtax_flow._pb.virtax./; s/^import virtax_flow\./import virtax._pb.virtax./'
find src/virtax/_pb -type d -exec touch {}/__init__.py \;
echo "regenerated $(find src/virtax/_pb -name '*_pb2*.py' | wc -l) modules"

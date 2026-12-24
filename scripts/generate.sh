#!/usr/bin/env bash
# Regenerate the Python stubs from the vendored protos.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m grpc_tools.protoc -I proto \
  --python_out=src/virtax_flow/_pb --grpc_python_out=src/virtax_flow/_pb --pyi_out=src/virtax_flow/_pb \
  $(find proto -name '*.proto' | sort)
# Generated modules import each other as `virtax.*` (the proto package);
# rewrite those imports to the `virtax_flow._pb.virtax.*` package path.
grep -rl '^from virtax\.\|^import virtax\.' src/virtax_flow/_pb | xargs -r sed -i -E \
  's/^from virtax\./from virtax_flow._pb.virtax./; s/^import virtax\./import virtax_flow._pb.virtax./'
find src/virtax_flow/_pb -type d -exec touch {}/__init__.py \;
echo "regenerated $(find src/virtax_flow/_pb -name '*_pb2*.py' | wc -l) modules"

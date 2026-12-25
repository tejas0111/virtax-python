# OCI image for the virtax-flow guest service.
# Register it on a cluster as:
#   [[cluster.guest_services]]
#   name = "virtax-flow"
#   image = "registry.example.com/virtax-flow-guest:0.1.0"
#   command = ["python", "-m", "virtax_flow", "guest-service"]
#   hooks = ["before-capture", "after-start-from-point", "after-wake"]
#
# Build from the repository root:
#   docker build -f guest/virtax-flow-guest.Dockerfile -t virtax-flow-guest:0.1.0 .
FROM python:3.13-slim
WORKDIR /opt/virtax-flow
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --system --uid 10001 --create-home flow
USER flow
ENTRYPOINT ["python", "-m", "virtax_flow", "guest-service"]

# OCI image for the virtax-flow guest service.
# Register it on a cluster as:
#   [[cluster.guest_services]]
#   name = "virtax-flow"
#   image = "registry.example.com/virtax-flow-guest:0.1.0"
#   command = ["/usr/local/bin/python3", "/virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py"]
#   hooks = ["before-capture", "after-start-from-point", "after-wake"]
#
# Build from the repository root:
#   docker build -f guest/virtax-flow-guest.Dockerfile -t virtax-flow-guest:0.1.0 .
FROM python:3.13-slim
WORKDIR /opt/virtax-flow
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --system --uid 10001 --create-home flow
COPY guest/guest_launcher.py /opt/virtax-flow/guest_launcher.py
USER flow
ENTRYPOINT ["python3", "/opt/virtax-flow/guest_launcher.py"]

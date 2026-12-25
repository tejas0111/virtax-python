# Standalone observer image: --serve reads and writes line-delimited JSON.
# For the virtax gRPC guest service, use guest/virtax-flow-guest.Dockerfile
# and follow docs/GUEST_SERVICE.md.
FROM python:3.13-slim
COPY state_agent.py /app/state_agent.py
ENTRYPOINT ["python3", "/app/state_agent.py"]
CMD ["--serve"]

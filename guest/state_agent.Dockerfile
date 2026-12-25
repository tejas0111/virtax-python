# Deployable in-guest state inspector for virtax memory-point workflows.
# Build and push to a registry your virtax cluster can pull, then reference it
# as a guest service or run it via Fs/Write + Inside/Exec (see docs/GUEST_STATE.md).
FROM python:3.13-slim
COPY state_agent.py /app/state_agent.py
ENTRYPOINT ["python3", "/app/state_agent.py"]
CMD ["--serve"]

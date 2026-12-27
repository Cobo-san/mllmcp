FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-kernel-weblauncher-spark-mcp" synaptic.agent_slug="kernel-weblauncher-spark-antigravity-mcp-agent"
WORKDIR /app
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV PORT="8106" AGENT_SLUG="kernel-weblauncher-spark-antigravity-mcp-agent" IPC_MAGIC="0x41494756"
EXPOSE 8106
CMD ["python3", "/app/entrypoint.py"]

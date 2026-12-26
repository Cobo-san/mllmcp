FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-kernel-memory-dataflow-validation-mcp" synaptic.agent_slug="kernel-memory-dataflow-validation-mcp-agent"
WORKDIR /app
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV PORT="8103" AGENT_SLUG="kernel-memory-dataflow-validation-mcp-agent" IPC_MAGIC="0x41494756"
EXPOSE 8103
CMD ["python3", "/app/entrypoint.py"]

FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-kernel-exo-p2p-genomics-mcp" synaptic.agent_slug="kernel-exo-p2p-genomics-mcp-agent"
WORKDIR /app
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV PORT="8109" AGENT_SLUG="kernel-exo-p2p-genomics-mcp-agent" IPC_MAGIC="0x41494756"
EXPOSE 8109
CMD ["python3", "/app/entrypoint.py"]

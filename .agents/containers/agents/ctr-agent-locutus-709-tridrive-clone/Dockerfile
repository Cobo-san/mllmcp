FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-locutus-709-tridrive-clone" synaptic.agent_slug="kernel-locutus-709-tridrive-clone-agent"
WORKDIR /app
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV PORT="8709" AGENT_SLUG="kernel-locutus-709-tridrive-clone-agent" IPC_MAGIC="0x41494756"
EXPOSE 8709
CMD ["python3", "/app/entrypoint.py"]

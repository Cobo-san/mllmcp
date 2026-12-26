FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-microllm-llama-worker-mcp" synaptic.agent_slug="microllm-llama-worker-mcp-agent"
WORKDIR /app
RUN pip install --no-cache-dir "mcp[cli]" fastmcp httpx
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV MCP_PORT="8010" MCP_TRANSPORT="http" MCP_HOST="0.0.0.0"
EXPOSE 8010
CMD ["python3", "/app/entrypoint.py"]

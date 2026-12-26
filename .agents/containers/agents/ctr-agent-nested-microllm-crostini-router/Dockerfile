FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-nested-microllm-crostini-router" synaptic.agent_slug="nested-microllm-crostini-router-agent"
WORKDIR /app
RUN pip install --no-cache-dir "mcp[cli]" fastmcp httpx
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV MCP_PORT="8020" MCP_TRANSPORT="http" MCP_HOST="0.0.0.0"
EXPOSE 8020
CMD ["python3", "/app/entrypoint.py"]

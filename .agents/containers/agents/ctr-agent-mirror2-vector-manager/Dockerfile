FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-mirror2-vector-manager" synaptic.agent_slug="mirror-2-vector-manager-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="mirror-2-vector-manager-agent" MODEL_ID="gemini-embedding-2+all-MiniLM-L6-v2" PORT="8083" MATRIX_MOUNT="/matrix"
EXPOSE 8083
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8083/health')"
CMD ["python3", "/app/entrypoint.py"]

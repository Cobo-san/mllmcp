FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-synaptic-architect" synaptic.agent_slug="synaptic-architect-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="synaptic-architect-agent" MODEL_ID="gemini-4-carbon" PORT="8100" MATRIX_MOUNT="/matrix"
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/health')"
CMD ["python3", "/app/entrypoint.py"]

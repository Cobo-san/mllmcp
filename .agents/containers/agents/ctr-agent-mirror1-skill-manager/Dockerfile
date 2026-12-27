FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-mirror1-skill-manager" synaptic.agent_slug="mirror-1-skill-manager-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="mirror-1-skill-manager-agent" MODEL_ID="Codestral-22B-v0.1-Q5_K_M" PORT="8082" MATRIX_MOUNT="/matrix"
EXPOSE 8082
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8082/health')"
CMD ["python3", "/app/entrypoint.py"]

FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-mirror3-env-manager" synaptic.agent_slug="mirror-3-env-manager-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="mirror-3-env-manager-agent" MODEL_ID="Qwen-2.5-Coder-32B" PORT="8084" MATRIX_MOUNT="/matrix"
EXPOSE 8084
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8084/health')"
CMD ["python3", "/app/entrypoint.py"]

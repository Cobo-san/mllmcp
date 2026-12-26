FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-embedded-tracer-telemetry" synaptic.agent_slug="embedded-tracer-telemetry-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="embedded-tracer-telemetry-agent" MODEL_ID="synaptic-self-healing-net-v1" PORT="8104" MATRIX_MOUNT="/matrix"
EXPOSE 8104
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8104/health')"
CMD ["python3", "/app/entrypoint.py"]

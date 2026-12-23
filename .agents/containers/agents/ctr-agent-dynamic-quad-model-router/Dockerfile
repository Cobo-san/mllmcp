FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-dynamic-quad-model-router" synaptic.agent_slug="dynamic-quad-model-router-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="dynamic-quad-model-router-agent" MODEL_ID="intel-onemkl-hyper-kernel-router" PORT="8080" MATRIX_MOUNT="/matrix"
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["python3", "/app/entrypoint.py"]

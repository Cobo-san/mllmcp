FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-qenta-captain-23qubit" synaptic.agent_slug="qenta-captain-23qubit-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="qenta-captain-23qubit-agent" MODEL_ID="Llama-3.3-70B-Instruct" PORT="8102" MATRIX_MOUNT="/matrix"
EXPOSE 8102
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8102/health')"
CMD ["python3", "/app/entrypoint.py"]

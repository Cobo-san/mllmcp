FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-ddh-integrity-vault-lock" synaptic.agent_slug="ddh-model-integrity-vault-lock-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="ddh-model-integrity-vault-lock-agent" MODEL_ID="sovereign-airgapped-gemma3-4b-it" PORT="8103" MATRIX_MOUNT="/matrix"
EXPOSE 8103
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8103/health')"
CMD ["python3", "/app/entrypoint.py"]

FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-custom-grant-bots-pwsh" synaptic.agent_slug="custom-grant-bots-pwsh-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="custom-grant-bots-pwsh-agent" MODEL_ID="gemini-4-neon" PORT="8105" MATRIX_MOUNT="/matrix"
EXPOSE 8105
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8105/health')"
CMD ["python3", "/app/entrypoint.py"]

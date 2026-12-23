FROM python:3.12-slim
LABEL synaptic.container_id="ctr-agent-consensus-verification-loop" synaptic.agent_slug="consensus-verification-loop-agent" synaptic.type="agent"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml
COPY entrypoint.py container_manifest.json agent_container.yaml /app/
ENV AGENT_SLUG="consensus-verification-loop-agent" MODEL_ID="DeepSeek-R1-70B-Security-Engine" PORT="8101" MATRIX_MOUNT="/matrix"
EXPOSE 8101
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8101/health')"
CMD ["python3", "/app/entrypoint.py"]

FROM python:3.12-slim
LABEL synaptic.container_id="ctr-ext-microsoft-foundry-gateway" synaptic.model_id="foundry-multi-model-catalog-bridge"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="foundry-multi-model-catalog-bridge" PORT="8100" MATRIX_MOUNT="/matrix"
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/health')"
CMD ["python3", "/app/entrypoint.py"]

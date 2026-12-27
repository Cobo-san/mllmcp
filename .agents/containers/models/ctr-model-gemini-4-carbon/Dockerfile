FROM python:3.12-slim
LABEL synaptic.container_id="ctr-model-gemini-4-carbon" synaptic.model_id="gemini-4-carbon"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="gemini-4-carbon" PORT="9101" MATRIX_MOUNT="/matrix"
EXPOSE 9101
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9101/health')"
CMD ["python3", "/app/entrypoint.py"]

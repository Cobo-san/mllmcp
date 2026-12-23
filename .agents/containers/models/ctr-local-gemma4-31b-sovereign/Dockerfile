FROM python:3.12-slim
LABEL synaptic.container_id="ctr-local-gemma4-31b-sovereign" synaptic.model_id="gemma-4-31b-it+gemma-4-26b-a4b-it"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="gemma-4-31b-it+gemma-4-26b-a4b-it" PORT="8098" MATRIX_MOUNT="/matrix"
EXPOSE 8098
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8098/health')"
CMD ["python3", "/app/entrypoint.py"]

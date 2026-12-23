FROM ghcr.io/ggerganov/llama.cpp:server-cuda
LABEL synaptic.container_id="ctr-local-uao-codestral-22b" synaptic.model_id="Codestral-22B-v0.1-Q5_K_M"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="Codestral-22B-v0.1-Q5_K_M" PORT="8093" MATRIX_MOUNT="/matrix"
EXPOSE 8093
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8093/health')"
CMD ["python3", "/app/entrypoint.py"]

FROM ghcr.io/ggerganov/llama.cpp:server-cuda
LABEL synaptic.container_id="ctr-local-qenta-qwen25-coder-32b" synaptic.model_id="Qwen-2.5-Coder-32B"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="Qwen-2.5-Coder-32B" PORT="8091" MATRIX_MOUNT="/matrix"
EXPOSE 8091
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8091/health')"
CMD ["python3", "/app/entrypoint.py"]

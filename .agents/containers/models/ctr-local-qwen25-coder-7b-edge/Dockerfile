FROM ghcr.io/ggerganov/llama.cpp:server
LABEL synaptic.container_id="ctr-local-qwen25-coder-7b-edge" synaptic.model_id="Qwen2.5-Coder-7B-Instruct"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="Qwen2.5-Coder-7B-Instruct" PORT="8095" MATRIX_MOUNT="/matrix"
EXPOSE 8095
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8095/health')"
CMD ["python3", "/app/entrypoint.py"]

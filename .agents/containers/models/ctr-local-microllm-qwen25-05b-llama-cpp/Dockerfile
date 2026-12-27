FROM ghcr.io/ggerganov/llama.cpp:server
LABEL synaptic.container_id="ctr-local-microllm-qwen25-05b-llama-cpp" synaptic.model_id="qwen2.5-0.5b-instruct-q4_k_m.gguf"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="qwen2.5-0.5b-instruct-q4_k_m.gguf" PORT="8080" MATRIX_MOUNT="/matrix"
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["python3", "/app/entrypoint.py"]

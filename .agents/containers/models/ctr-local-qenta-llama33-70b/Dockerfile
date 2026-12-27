FROM ghcr.io/ggerganov/llama.cpp:server-cuda
LABEL synaptic.container_id="ctr-local-qenta-llama33-70b" synaptic.model_id="Llama-3.3-70B-Instruct"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="Llama-3.3-70B-Instruct" PORT="8090" MATRIX_MOUNT="/matrix"
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/health')"
CMD ["python3", "/app/entrypoint.py"]

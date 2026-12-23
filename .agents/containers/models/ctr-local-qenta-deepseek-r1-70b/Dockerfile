FROM ghcr.io/ggerganov/llama.cpp:server-cuda
LABEL synaptic.container_id="ctr-local-qenta-deepseek-r1-70b" synaptic.model_id="DeepSeek-R1-70B-Security-Engine"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="DeepSeek-R1-70B-Security-Engine" PORT="8092" MATRIX_MOUNT="/matrix"
EXPOSE 8092
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8092/health')"
CMD ["python3", "/app/entrypoint.py"]

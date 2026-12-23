FROM ghcr.io/ggerganov/llama.cpp:server
LABEL synaptic.container_id="ctr-local-sovereign-kernel-llm" synaptic.model_id="sovereign-airgapped-gemma3-4b-it"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="sovereign-airgapped-gemma3-4b-it" PORT="8099" MATRIX_MOUNT="/matrix"
EXPOSE 8099
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8099/health')"
CMD ["python3", "/app/entrypoint.py"]

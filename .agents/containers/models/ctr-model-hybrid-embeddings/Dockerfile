FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
LABEL synaptic.container_id="ctr-model-hybrid-embeddings" synaptic.model_id="gemini-embedding-2+all-MiniLM-L6-v2"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="gemini-embedding-2+all-MiniLM-L6-v2" PORT="9105" MATRIX_MOUNT="/matrix"
EXPOSE 9105
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9105/health')"
CMD ["python3", "/app/entrypoint.py"]

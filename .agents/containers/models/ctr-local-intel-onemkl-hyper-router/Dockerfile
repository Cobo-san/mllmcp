FROM python:3.12-slim
LABEL synaptic.container_id="ctr-local-intel-onemkl-hyper-router" synaptic.model_id="intel-onemkl-hyper-kernel-router"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="intel-onemkl-hyper-kernel-router" PORT="8089" MATRIX_MOUNT="/matrix"
EXPOSE 8089
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8089/health')"
CMD ["python3", "/app/entrypoint.py"]

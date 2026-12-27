FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-devel
LABEL synaptic.container_id="ctr-model-local-lora-sft" synaptic.model_id="local-lora-sft-adapter"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="local-lora-sft-adapter" PORT="9108" MATRIX_MOUNT="/matrix"
EXPOSE 9108
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9108/health')"
CMD ["python3", "/app/entrypoint.py"]

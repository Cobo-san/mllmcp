FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
LABEL synaptic.container_id="ctr-local-qenta-flux-musicgen" synaptic.model_id="FLUX.1-schnell+Meta-MusicGen"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="FLUX.1-schnell+Meta-MusicGen" PORT="8097" MATRIX_MOUNT="/matrix"
EXPOSE 8097
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8097/health')"
CMD ["python3", "/app/entrypoint.py"]

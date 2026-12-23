FROM ubuntu:24.04
LABEL synaptic.container_id="ctr-local-qenta-whisper-piper" synaptic.model_id="Whisper.cpp+Piper-TTS"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="Whisper.cpp+Piper-TTS" PORT="8094" MATRIX_MOUNT="/matrix"
EXPOSE 8094
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8094/health')"
CMD ["python3", "/app/entrypoint.py"]

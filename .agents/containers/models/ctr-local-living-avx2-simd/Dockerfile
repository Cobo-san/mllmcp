FROM gcc:14-bookworm
LABEL synaptic.container_id="ctr-local-living-avx2-simd" synaptic.model_id="avx2-native-simd-cpu-engine"
WORKDIR /app
RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas
COPY entrypoint.py container_manifest.json /app/
ENV MODEL_ID="avx2-native-simd-cpu-engine" PORT="8098" MATRIX_MOUNT="/matrix"
EXPOSE 8098
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8098/health')"
CMD ["python3", "/app/entrypoint.py"]

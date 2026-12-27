#!/usr/bin/env bash
# ==============================================================================
# Synaptic 3-Way Matrix — Universal Docker Builder & Launcher (Local & Codespaces)
# Usage:
#   ./scripts/build_all_containers.sh                  # Build all models & agents (Codespaces-safe slim base)
#   ./scripts/build_all_containers.sh --gpu            # Build using full CUDA/GGUF production Dockerfiles
#   ./scripts/build_all_containers.sh --push           # Push built images to ghcr.io/$GITHUB_REPOSITORY_OWNER
#   ./scripts/build_all_containers.sh --up agents      # Build and start a docker-compose profile (cloud-models|local-models|agents|all)
#   ./scripts/build_all_containers.sh --cluster <id>   # Launch a specific multi-agent cluster compose stack
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OWNER="${GITHUB_REPOSITORY_OWNER:-synaptic-matrix}"
TAG="${IMAGE_TAG:-latest}"
DOCKERFILE_MODEL="Dockerfile.codespaces"
DO_PUSH=0
UP_PROFILE=""
CLUSTER_ID=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --gpu)
      DOCKERFILE_MODEL="Dockerfile"
      shift
      ;;
    --push)
      DO_PUSH=1
      shift
      ;;
    --up)
      UP_PROFILE="${2:-all}"
      shift 2
      ;;
    --cluster)
      CLUSTER_ID="${2:-}"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo "=== [1/3] Building All Model Containers (dockerfile=${DOCKERFILE_MODEL}) ==="
for mdir in .agents/containers/models/*/; do
  [[ -d "$mdir" ]] || continue
  cid="$(basename "$mdir")"
  df="${mdir}${DOCKERFILE_MODEL}"
  [[ -f "$df" ]] || df="${mdir}Dockerfile"
  img="ghcr.io/${OWNER}/${cid}:${TAG}"
  echo "  -> Building model container: ${img}"
  docker build -f "$df" -t "$img" "$mdir"
  if [[ "$DO_PUSH" -eq 1 ]]; then
    docker push "$img"
  fi
done

echo "=== [2/3] Building All Standalone Agent Containers ==="
for adir in .agents/containers/agents/*/; do
  [[ -d "$adir" ]] || continue
  cid="$(basename "$adir")"
  img="ghcr.io/${OWNER}/${cid}:${TAG}"
  echo "  -> Building agent container: ${img}"
  docker build -f "${adir}Dockerfile" -t "$img" "$adir"
  if [[ "$DO_PUSH" -eq 1 ]]; then
    docker push "$img"
  fi
done

echo "=== [3/3] Validating Root & Cluster Docker Compose YAMLs ==="
SYNAPTIC_DOCKERFILE="$DOCKERFILE_MODEL" docker compose -f docker-compose.yml --profile all config -q
echo "  [+] Root docker-compose.yml validated!"

for cfile in .agents/containers/clusters/*/docker-compose.cluster.yml; do
  [[ -f "$cfile" ]] || continue
  echo "  [+] Cluster stack present: $cfile"
done

if [[ -n "$CLUSTER_ID" ]]; then
  TARGET_COMPOSE=".agents/containers/clusters/${CLUSTER_ID}/docker-compose.cluster.yml"
  echo "=== Launching Cluster Stack: ${CLUSTER_ID} ==="
  docker compose -f "$TARGET_COMPOSE" up -d --build
fi

if [[ -n "$UP_PROFILE" ]]; then
  echo "=== Launching Fleet Profile: ${UP_PROFILE} ==="
  SYNAPTIC_DOCKERFILE="$DOCKERFILE_MODEL" docker compose -f docker-compose.yml --profile "$UP_PROFILE" up -d --build
fi

echo "=== Synaptic Container Build Pipeline Complete ==="

#!/usr/bin/env bash
# ==============================================================================
# Tri-Registry Publisher: Google Cloud Artifact Registry + GitHub GHCR + Docker Hub
# Usage:
#   ./scripts/register_all_artifact_registries.sh --dry-run
#   ./scripts/register_all_artifact_registries.sh --google          # Push via Docker or Cloud Build to GCP GAR
#   ./scripts/register_all_artifact_registries.sh --github          # Push 41 images to ghcr.io/itsafugazi/mllmcp + Release bundles
#   ./scripts/register_all_artifact_registries.sh --dockerhub       # Push 41 images to docker.io/$DOCKERHUB_USERNAME
#   ./scripts/register_all_artifact_registries.sh --all             # Publish to all 3 registries in one pass
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

GCP_PROJECT_ID="${GCP_PROJECT_ID:-gpufail}"
GAR_LOCATION="${GAR_LOCATION:-us-central1}"
GAR_DOCKER_REPO="${GAR_DOCKER_REPO:-mllmcp-containers}"
GAR_PYTHON_REPO="${GAR_PYTHON_REPO:-mllmcp-python}"
GAR_GENERIC_REPO="${GAR_GENERIC_REPO:-mllmcp-bundles}"
GH_OWNER="${GITHUB_REPOSITORY_OWNER:-itsafugazi}"
GH_REPO="${GH_REPO:-mllmcp}"
DOCKERHUB_USERNAME="${DOCKERHUB_USERNAME:-sounddharma}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
DOCKERFILE_MODEL="${DOCKERFILE_MODEL:-Dockerfile.codespaces}"

DO_GOOGLE=0
DO_GITHUB=0
DO_DOCKERHUB=0
DRY_RUN=0

if [[ $# -eq 0 ]]; then DRY_RUN=1; fi
while [[ $# -gt 0 ]]; do
  case "$1" in
    --google) DO_GOOGLE=1; shift ;;
    --github) DO_GITHUB=1; shift ;;
    --dockerhub) DO_DOCKERHUB=1; shift ;;
    --all) DO_GOOGLE=1; DO_GITHUB=1; DO_DOCKERHUB=1; shift ;;
    --gpu) DOCKERFILE_MODEL='Dockerfile'; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "Unknown flag: $1"; exit 1 ;;
  esac
done

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[DRY-RUN] $*"
  else
    "$@"
  fi
}

echo "=== [0] Validating artifact-registry.yaml (67 Registered Artifact Targets) ==="
python3 -c "import yaml; d=yaml.safe_load(open('artifact-registry.yaml')); print('Registered artifacts:', d['summary_counts'])"

if [[ "$DO_GOOGLE" -eq 1 ]]; then
  : "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID to push to Google Cloud Artifact Registry}"
  echo "=== [Google Cloud Artifact Registry] Provisioning Docker, Python & Generic Repositories ==="
  run_cmd gcloud artifacts repositories create "$GAR_DOCKER_REPO" --repository-format=docker --location="$GAR_LOCATION" --project="$GCP_PROJECT_ID" || true
  run_cmd gcloud artifacts repositories create "$GAR_PYTHON_REPO" --repository-format=python --location="$GAR_LOCATION" --project="$GCP_PROJECT_ID" || true
  run_cmd gcloud artifacts repositories create "$GAR_GENERIC_REPO" --repository-format=generic --location="$GAR_LOCATION" --project="$GCP_PROJECT_ID" || true
  if ! command -v docker >/dev/null 2>&1; then
    echo "Local Docker daemon not present (e.g. Colab VM) -> Submitting remote build via Google Cloud Build (cloudbuild.yaml)..."
    run_cmd gcloud builds submit --config=cloudbuild.yaml --project="$GCP_PROJECT_ID" --substitutions="_GAR_LOCATION=${GAR_LOCATION},_IMAGE_TAG=${IMAGE_TAG}" .
  else
    run_cmd gcloud auth configure-docker "${GAR_LOCATION}-docker.pkg.dev" --quiet
  fi
fi

if command -v docker >/dev/null 2>&1 || [[ "$DRY_RUN" -eq 1 ]]; then
  for kind in models agents; do
    for dir in .agents/containers/${kind}/*/; do
      [[ -d "$dir" ]] || continue
      cid="$(basename "$dir")"
      df="${dir}Dockerfile"
      if [[ "$kind" == "models" && -f "${dir}${DOCKERFILE_MODEL}" ]]; then df="${dir}${DOCKERFILE_MODEL}"; fi
      local_tag="mllmcp/${cid}:${IMAGE_TAG}"
      if [[ "$DO_GOOGLE" -eq 1 || "$DO_GITHUB" -eq 1 || "$DO_DOCKERHUB" -eq 1 || "$DRY_RUN" -eq 1 ]]; then
        run_cmd docker build -f "$df" -t "$local_tag" "$dir"
      fi
      if [[ "$DO_GOOGLE" -eq 1 ]]; then
        gar_uri="${GAR_LOCATION}-docker.pkg.dev/${GCP_PROJECT_ID:-YOUR_GCP_PROJECT}/${GAR_DOCKER_REPO}/${cid}:${IMAGE_TAG}"
        run_cmd docker tag "$local_tag" "$gar_uri"
        run_cmd docker push "$gar_uri"
      fi
      if [[ "$DO_GITHUB" -eq 1 ]]; then
        ghcr_uri="ghcr.io/${GH_OWNER}/${GH_REPO}/${cid}:${IMAGE_TAG}"
        run_cmd docker tag "$local_tag" "$ghcr_uri"
        run_cmd docker push "$ghcr_uri"
      fi
      if [[ "$DO_DOCKERHUB" -eq 1 ]]; then
        dh_uri="docker.io/${DOCKERHUB_USERNAME}/mllmcp-${cid}:${IMAGE_TAG}"
        run_cmd docker tag "$local_tag" "$dh_uri"
        run_cmd docker push "$dh_uri"
      fi
    done
  done
fi

echo "=== Tri-Registry Registration & Publish Pipeline Complete ==="

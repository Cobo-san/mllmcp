#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

VERSION="v0.1.0"
REPO="ItsaFugazi/mllmcp"
TAR="llama-server-armeabi-v7a-${VERSION}.tar.gz"
BASE_URL="https://github.com/${REPO}/releases/download/${VERSION}"
INSTALL_DIR="${HOME}/3ai_mcp"
BIN_DIR="${INSTALL_DIR}/bin"

echo "[1/5] Installing Termux dependencies..."
pkg update -y && pkg install -y curl python tar coreutils git

echo "[2/5] Downloading ${TAR} and checksum..."
mkdir -p "${BIN_DIR}" "${HOME}/.termux/boot"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
cd "${TMP_DIR}"
curl -fsSLO "${BASE_URL}/${TAR}"
curl -fsSLO "${BASE_URL}/${TAR}.sha256"

echo "[3/5] Verifying SHA256 checksum..."
sha256sum -c "${TAR}.sha256"

echo "[4/5] Extracting llama-server and shared libraries to ${BIN_DIR}..."
tar -xzvf "${TAR}" -C "${BIN_DIR}"
chmod +x "${BIN_DIR}/llama-server"

echo "[5/5] Fetching mllmcp scripts..."
git clone --depth 1 --branch "${VERSION}" "https://github.com/${REPO}.git" "${TMP_DIR}/repo"
cp -f "${TMP_DIR}/repo/scripts/microllm_mcp.py" "${INSTALL_DIR}/"
cp -f "${TMP_DIR}/repo/scripts/start_edge_ai.sh" "${HOME}/.termux/boot/"
chmod +x "${INSTALL_DIR}/microllm_mcp.py" "${HOME}/.termux/boot/start_edge_ai.sh"

echo "Done. Binary installed at: ${BIN_DIR}/llama-server"
echo "Note: Export LD_LIBRARY_PATH=${BIN_DIR}:\$LD_LIBRARY_PATH when running llama-server if needed."

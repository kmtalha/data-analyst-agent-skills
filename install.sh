#!/usr/bin/env bash
# One-line installer for data-analyst-agent-skills (macOS / Linux)
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.sh | bash
# Optional client flag:
#   curl -fsSL https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.sh | bash -s -- --client all

set -euo pipefail

REPO_URL="https://github.com/kmtalha/data-analyst-agent-skills.git"
INSTALL_DIR="${ANALYST_INSTALL_DIR:-$HOME/.data-analyst-agent-skills}"
CLIENT="${ANALYST_CLIENT:-antigravity}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --client)
      CLIENT="$2"
      shift 2
      ;;
    --dir)
      INSTALL_DIR="$2"
      shift 2
      ;;
    *)
      shift
      ;;
  esac
done

if ! command -v git >/dev/null 2>&1; then
  echo "[ERROR] git is required but not installed." >&2
  exit 1
fi

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "[ERROR] Python 3.10+ is required but not installed." >&2
  exit 1
fi

echo ""
echo "=== Installing data-analyst-agent-skills ==="
echo "Install path : $INSTALL_DIR"
echo "Target client: $CLIENT"
echo ""

if [[ -d "$INSTALL_DIR/.git" ]]; then
  echo "[1/2] Updating existing installation..."
  git -C "$INSTALL_DIR" pull --ff-only
else
  echo "[1/2] Cloning repository..."
  git clone "$REPO_URL" "$INSTALL_DIR"
fi

echo "[2/2] Setting up MCP server & installing skills..."
"$PYTHON_BIN" "$INSTALL_DIR/scripts/setup_mcp.py" --client "$CLIENT" --install-skills

echo ""
echo "[DONE] data-analyst-agent-skills is installed!"
echo "Open a new chat in any workspace and start analyzing your data."

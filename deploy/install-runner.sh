#!/usr/bin/env bash
# Installs a GitHub Actions self-hosted runner on the server (HOME-VM mode: GitHub cannot reach the VM over SSH,
# so the VM pulls jobs instead). Run as user "deploy".
# Get the token: repo -> Settings -> Actions -> Runners -> New self-hosted runner (valid for 1 hour).
#   deploy/install-runner.sh <REGISTRATION_TOKEN>
set -euo pipefail
TOKEN="${1:?usage: $0 <registration-token>}"
REPO_URL="${REPO_URL:-https://github.com/vitaliitsymbalkb2025-code/CVrepo}"
DIR="$HOME/actions-runner"

ARCH="$(uname -m)"; case "$ARCH" in x86_64) RA=x64;; aarch64) RA=arm64;; *) echo "unsupported arch $ARCH"; exit 1;; esac
VER="$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"].lstrip("v"))')"

mkdir -p "$DIR" && cd "$DIR"
curl -fsSL -o runner.tgz "https://github.com/actions/runner/releases/download/v${VER}/actions-runner-linux-${RA}-${VER}.tar.gz"
tar xzf runner.tgz && rm runner.tgz
./config.sh --unattended --url "$REPO_URL" --token "$TOKEN" --name "cv-vm" --labels "cv-vm" --replace
sudo ./svc.sh install deploy
sudo ./svc.sh start
echo "Runner installed and started (label: cv-vm)."

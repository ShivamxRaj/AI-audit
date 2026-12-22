#!/usr/bin/env bash
set -euo pipefail

PREV_SHA="${1:?Usage: rollback.sh <previous-git-sha>}"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

git fetch --all --tags
git checkout "$PREV_SHA"
"$REPO_DIR/ops/scripts/deploy.sh" "$PREV_SHA"

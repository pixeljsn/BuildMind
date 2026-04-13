#!/usr/bin/env bash
set -euo pipefail

: "${IMAGE_URI:?IMAGE_URI is required}"

DECISION_FILE="${DECISION_FILE:-decision.json}"
REPO_NAME="${REPO_NAME:-unknown-repo}"

BUILD_STRATEGY="$(jq -r '.build_strategy' "$DECISION_FILE")"
LANGUAGE="$(jq -r '.language' "$DECISION_FILE")"
RUNTIME_VERSION="$(jq -r '.runtime_version' "$DECISION_FILE")"

set_buildpack_runtime_env() {
  if [[ "$RUNTIME_VERSION" == "auto" || -z "$RUNTIME_VERSION" ]]; then
    return 0
  fi

  case "$LANGUAGE" in
    python)
      export BP_CPYTHON_VERSION="$RUNTIME_VERSION"
      ;;
    java)
      export BP_JVM_VERSION="$RUNTIME_VERSION"
      ;;
    go)
      export BP_GO_VERSION="$RUNTIME_VERSION"
      ;;
    node)
      export BP_NODE_VERSION="$RUNTIME_VERSION"
      ;;
  esac
}

if [[ "$BUILD_STRATEGY" == "buildpacks" ]]; then
  set_buildpack_runtime_env
  if pack build "$IMAGE_URI" --builder paketobuildpacks/builder:base; then
    python observability.py --repo "$REPO_NAME" --status success
    exit 0
  fi

  echo "Buildpacks build failed; falling back to docker build"
  docker build -t "$IMAGE_URI" .
  python observability.py --repo "$REPO_NAME" --status success --fallback-used
else
  docker build -t "$IMAGE_URI" .
  python observability.py --repo "$REPO_NAME" --status success
fi

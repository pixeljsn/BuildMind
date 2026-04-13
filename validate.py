#!/usr/bin/env python3
"""Validate AI output and emit final decision for build execution."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SUPPORTED_LANGUAGES = {"python", "node", "java", "go"}
REQUIRED_KEYS = {
    "language",
    "framework",
    "project_type",
    "entrypoint",
    "build_strategy",
    "confidence",
    "missing_files",
    "buildpack_env",
    "runtime_version",
    "version_source",
}


def validate(payload: dict[str, Any]) -> dict[str, Any]:
    missing = REQUIRED_KEYS - set(payload.keys())
    if missing:
        raise ValueError(f"Missing required keys: {sorted(missing)}")

    language = str(payload["language"]).lower()
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")

    confidence = float(payload["confidence"])
    strategy = str(payload["build_strategy"]).lower()

    if strategy not in {"buildpacks", "dockerfile"}:
        strategy = "dockerfile"

    if confidence < 0.75:
        strategy = "dockerfile"

    decision = {
        "language": language,
        "framework": str(payload["framework"]).lower(),
        "project_type": str(payload["project_type"]).lower(),
        "entrypoint": str(payload["entrypoint"]),
        "confidence": confidence,
        "build_strategy": strategy,
        "missing_files": list(payload["missing_files"]),
        "buildpack_env": dict(payload["buildpack_env"]),
        "runtime_version": str(payload["runtime_version"]),
        "version_source": str(payload["version_source"]),
    }
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="analysis.json")
    parser.add_argument("--output", default="decision.json")
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    decision = validate(payload)
    Path(args.output).write_text(json.dumps(decision, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote validated decision to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

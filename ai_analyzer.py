#!/usr/bin/env python3
"""Analyze a repository and emit deterministic JSON for build decisions."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
from pathlib import Path
from typing import Any

SUPPORTED_LANGUAGES = {"python", "node", "java", "go"}

PROMPT_TEMPLATE = """
Analyze this repository and return ONLY valid JSON.

Rules:
- No explanation
- No markdown
- Only JSON

Required schema keys:
- language
- framework
- project_type
- entrypoint
- build_strategy
- confidence
- missing_files
- buildpack_env
- runtime_version
- version_source

Repository file list:
{repo_listing}
""".strip()


def list_repo_files(repo_root: Path, limit: int = 500) -> list[str]:
    files: list[str] = []
    for path in sorted(repo_root.rglob("*")):
        if ".git" in path.parts or path.is_dir():
            continue
        files.append(str(path.relative_to(repo_root)))
        if len(files) >= limit:
            break
    return files


async def _run_query(prompt: str, model: str) -> str:
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, TextBlock, query

    options = ClaudeAgentOptions(
        model=model,
        max_turns=1,
        temperature=0,
        allowed_tools=[],
    )

    output = ""
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    output += block.text
    return output.strip()


def _extract_regex(path: Path, pattern: str, group: int = 1) -> str | None:
    if not path.exists():
        return None
    match = re.search(pattern, path.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE)
    if not match:
        return None
    return match.group(group).strip()


def detect_runtime_version(repo_root: Path, language: str) -> tuple[str, str]:
    if language == "python":
        for file_name, source in [
            ("runtime.txt", "runtime.txt"),
            (".python-version", ".python-version"),
        ]:
            file_path = repo_root / file_name
            if file_path.exists():
                return file_path.read_text(encoding="utf-8").strip(), source

        pyproject = repo_root / "pyproject.toml"
        version = _extract_regex(pyproject, r"requires-python\s*=\s*['\"]([^'\"]+)['\"]")
        if version:
            return version, "pyproject.toml:requires-python"

        return "auto", "undetected"

    if language == "java":
        pom_version = _extract_regex(repo_root / "pom.xml", r"<maven\.compiler\.release>([^<]+)</maven\.compiler\.release>")
        if pom_version:
            return pom_version, "pom.xml:maven.compiler.release"

        gradle_version = _extract_regex(repo_root / "build.gradle", r"sourceCompatibility\s*=\s*['\"]([^'\"]+)['\"]")
        if gradle_version:
            return gradle_version, "build.gradle:sourceCompatibility"

        return "auto", "undetected"

    if language == "go":
        go_mod = _extract_regex(repo_root / "go.mod", r"^go\s+([0-9]+\.[0-9]+(?:\.[0-9]+)?)$")
        if go_mod:
            return go_mod, "go.mod:go"
        return "auto", "undetected"

    if language == "node":
        package_json = repo_root / "package.json"
        if package_json.exists():
            try:
                pkg = json.loads(package_json.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pkg = {}
            engines = pkg.get("engines", {})
            node_version = engines.get("node") if isinstance(engines, dict) else None
            if node_version:
                return str(node_version), "package.json:engines.node"
        return "auto", "undetected"

    return "auto", "undetected"


def _fallback_output(repo_root: Path) -> dict[str, Any]:
    has_python = any(repo_root.glob("*.py")) or (repo_root / "requirements.txt").exists()
    has_node = (repo_root / "package.json").exists()
    has_java = (repo_root / "pom.xml").exists() or (repo_root / "build.gradle").exists()
    has_go = (repo_root / "go.mod").exists() or any(repo_root.glob("*.go"))

    language = "python" if has_python else "node" if has_node else "java" if has_java else "go" if has_go else "python"
    entrypoint = (
        "main.py"
        if language == "python"
        else "index.js"
        if language == "node"
        else "Main.java"
        if language == "java"
        else "main.go"
    )
    runtime_version, version_source = detect_runtime_version(repo_root, language)

    return {
        "language": language,
        "framework": "unknown",
        "project_type": "single-service",
        "entrypoint": entrypoint,
        "build_strategy": "dockerfile",
        "confidence": 0.5,
        "missing_files": [],
        "buildpack_env": {},
        "runtime_version": runtime_version,
        "version_source": version_source,
    }


def _normalize(data: dict[str, Any], repo_root: Path) -> dict[str, Any]:
    normalized = {
        "language": str(data.get("language", "")).lower(),
        "framework": str(data.get("framework", "unknown")).lower(),
        "project_type": str(data.get("project_type", "single-service")).lower(),
        "entrypoint": str(data.get("entrypoint", "")),
        "build_strategy": str(data.get("build_strategy", "dockerfile")).lower(),
        "confidence": float(data.get("confidence", 0.0)),
        "missing_files": data.get("missing_files", []),
        "buildpack_env": data.get("buildpack_env", {}),
        "runtime_version": str(data.get("runtime_version", "auto")).strip() or "auto",
        "version_source": str(data.get("version_source", "ai")).strip() or "ai",
    }

    if normalized["language"] not in SUPPORTED_LANGUAGES:
        normalized["build_strategy"] = "dockerfile"

    if normalized["confidence"] < 0.75:
        normalized["build_strategy"] = "dockerfile"

    if normalized["build_strategy"] not in {"buildpacks", "dockerfile"}:
        normalized["build_strategy"] = "dockerfile"

    if normalized["runtime_version"] == "auto" or normalized["version_source"] == "ai":
        detected_version, detected_source = detect_runtime_version(repo_root, normalized["language"])
        if detected_source != "undetected":
            normalized["runtime_version"] = detected_version
            normalized["version_source"] = detected_source

    return normalized


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    parser.add_argument("--output", default="analysis.json")
    parser.add_argument("--model", default=os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-latest"))
    args = parser.parse_args()

    repo_root = Path(args.repo).resolve()
    listing = list_repo_files(repo_root)
    prompt = PROMPT_TEMPLATE.format(repo_listing=json.dumps(listing, indent=2))

    try:
        response = asyncio.run(_run_query(prompt, args.model))
        payload = json.loads(response)
    except Exception:
        payload = _fallback_output(repo_root)

    normalized = _normalize(payload, repo_root)
    Path(args.output).write_text(json.dumps(normalized, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote analysis to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

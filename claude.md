# AI Build Intelligence Platform (Claude Agent SDK + Buildpacks)

## Core Principle

**AI + Guardrails + Buildpacks**

This repository uses AI for repository understanding and strategy recommendation, applies deterministic guardrails, and executes builds via Buildpacks-first with Docker fallback.

## Required AI Output Contract

```json
{
  "language": "python | node | java | go",
  "framework": "fastapi | react | spring | gin",
  "project_type": "single-service | monorepo",
  "entrypoint": "main.py",
  "build_strategy": "buildpacks | dockerfile",
  "confidence": 0.0,
  "missing_files": [],
  "buildpack_env": {},
  "runtime_version": "3.12 | 21 | 1.22 | auto",
  "version_source": "pyproject.toml | go.mod | pom.xml | ai | undetected"
}
```

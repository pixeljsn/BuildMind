# BuildMind: AI Build Intelligence Platform

BuildMind combines Claude Agent SDK analysis with deterministic guardrails to choose a build strategy:

- **Buildpacks first**
- **Docker fallback**
- **JSON contract validation**
- **Observability event logging**
- **Runtime version detection (Python/Java/Node/Go)**

## Files

- `ai_analyzer.py`: Runs Claude Agent SDK `query()` to detect repo characteristics and emits `analysis.json`.
- `validate.py`: Enforces schema + strategy guardrails and writes `decision.json`.
- `build_executor.sh`: Executes buildpacks path or docker fallback, and maps detected runtime versions to Buildpack env vars.
- `observability.py`: Writes JSONL build events.
- `buildspec.yml`: AWS CodeBuild orchestration.
- `claude.md`: Platform specification source.

## How runtime versions are determined

1. AI can propose `runtime_version` and `version_source`.
2. Guardrail logic re-checks source files and overrides if explicit versions are found.
3. Buildpacks receives version hints via:
   - `BP_CPYTHON_VERSION` for Python
   - `BP_JVM_VERSION` for Java
   - `BP_NODE_VERSION` for Node.js
   - `BP_GO_VERSION` for Go

If no version is found, the system sets `runtime_version: auto` and lets Buildpacks resolve a compatible default.

## Local dry-run

```bash
python ai_analyzer.py --repo . --output analysis.json
python validate.py --input analysis.json --output decision.json
IMAGE_URI=example/buildmind:dev REPO_NAME=buildmind bash build_executor.sh
```

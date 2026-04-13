#!/usr/bin/env python3
"""Simple observability logger for build strategy decisions and outcomes."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--decision", default="decision.json")
    parser.add_argument("--status", required=True)
    parser.add_argument("--fallback-used", action="store_true")
    parser.add_argument("--event-log", default="build_events.jsonl")
    args = parser.parse_args()

    decision = json.loads(Path(args.decision).read_text(encoding="utf-8"))
    event = {
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "repo": args.repo,
        "language": decision.get("language"),
        "framework": decision.get("framework"),
        "confidence": decision.get("confidence"),
        "strategy": decision.get("build_strategy"),
        "fallback_used": bool(args.fallback_used),
        "status": args.status,
    }

    with Path(args.event_log).open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(event) + "\n")

    print(json.dumps(event))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Content-addressed cache for deterministic tool work (compiled simulators, proof verdicts).

A key covers every input: source text, options and tool versions. Simulation RESULTS are never
cached: tests and checkers always execute. Set NO_CACHE=1 to force everything to be redone.
"""
import fcntl
import functools
import hashlib
import json
import os
import subprocess
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("PG_CACHE") or ROOT / "build" / "cache")
ENABLED = os.environ.get("NO_CACHE", "0") in ("", "0")


@functools.lru_cache(maxsize=None)
def tool_version(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def digest(*parts):
    h = hashlib.sha256()
    for p in parts:
        data = p if isinstance(p, bytes) else str(p).encode()
        h.update(len(data).to_bytes(8, "little") + data)
    return h.hexdigest()


@contextmanager
def locked(path):
    """Inter-process lock, so two workers never build the same thing at once."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{path}.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def cached(kind, key_parts, compute):
    """Return compute() (JSON-serialisable), reusing an earlier result for identical inputs."""
    path = CACHE / kind / f"{digest(*key_parts)}.json"
    with locked(path):
        if ENABLED and path.exists():
            return json.loads(path.read_text())
        value = compute()                      # an exception propagates and nothing is stored
        tmp = path.with_suffix(f".{uuid.uuid4().hex}")
        tmp.write_text(json.dumps(value))
        tmp.replace(path)
        return value

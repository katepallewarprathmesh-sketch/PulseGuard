"""Record what produced a set of artifacts: commit, tool versions and file checksums."""
import hashlib
import json
import os
from pathlib import Path

from benchmarks.run import REPORTS, cmd, environment


def main():
    files = sorted(p for p in REPORTS.rglob("*") if p.is_file() and p.suffix in {".json", ".md", ".png"}
                   and p.name != "manifest.json")
    (REPORTS / "manifest.json").write_text(json.dumps({
        "commit": os.environ.get("GITHUB_SHA") or cmd("git", "rev-parse", "HEAD"),
        "run_id": os.environ.get("GITHUB_RUN_ID"), "environment": environment(),
        "sha256": {str(p.relative_to(REPORTS)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    }, indent=1))
    print("manifest:", len(files), "files")


if __name__ == "__main__":
    main()

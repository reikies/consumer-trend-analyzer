from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--browser.gatherUsageStats=false",
    ]
    if len(sys.argv) > 1:
        cmd.extend(sys.argv[1:])
    result = subprocess.run(cmd, cwd=ROOT, check=False)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()

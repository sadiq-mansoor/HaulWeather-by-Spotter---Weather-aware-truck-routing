"""Build the React assets before Vercel collects Django static files."""

import os
import shutil
import subprocess
from pathlib import Path


def main():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    subprocess.run([npm, "ci", "--prefix", "frontend"], check=True)
    subprocess.run([npm, "run", "build", "--prefix", "frontend"], check=True)
    # Keep Node's development tree out of the Django function bundle.
    shutil.rmtree(Path("frontend") / "node_modules", ignore_errors=True)


if __name__ == "__main__":
    main()

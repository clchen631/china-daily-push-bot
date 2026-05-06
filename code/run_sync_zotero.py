import subprocess
import sys
import os
from datetime import datetime

PYTHON = r"E:\Python\Python安装位置\python.exe"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_ROOT = os.path.join(SCRIPT_DIR, "..", "output")

LOG_DIR = os.path.join(OUTPUT_ROOT, "logs")
LOG_FILE = os.path.join(LOG_DIR, "sync_zotero.log")

os.makedirs(LOG_DIR, exist_ok=True)


def log(msg):
    timestamp = datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    line = f"{timestamp} {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    log("===== Zotero Sync =====")

    script_path = os.path.join(SCRIPT_DIR, "sync_zotero.py")
    result = subprocess.run(
        [PYTHON, script_path],
        cwd=SCRIPT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.stdout:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(result.stdout)
    if result.stderr:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(result.stderr)
    if result.returncode != 0:
        log(f"ERROR: sync_zotero.py exited with code {result.returncode}")
        sys.exit(1)
    log("===== Done =====")


if __name__ == "__main__":
    main()

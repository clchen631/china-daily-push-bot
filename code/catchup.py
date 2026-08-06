import os
import sys
import subprocess
import requests
from datetime import date, timedelta, datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PYTHON = r"E:\Python\Python安装位置\python.exe"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_ROOT = os.path.join(SCRIPT_DIR, "..", "output")
MD_DIR = os.path.join(OUTPUT_ROOT, "md")
PDF_DIR = os.path.join(OUTPUT_ROOT, "pdf")
LOG_DIR = os.path.join(OUTPUT_ROOT, "logs")
LOG_FILE = os.path.join(LOG_DIR, "catchup.log")


def log(msg):
    line = f"{datetime.now().strftime('[%Y-%m-%d %H:%M:%S]')} {msg}"
    print(line)
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def has_network():
    try:
        requests.get("https://www.chinadaily.com.cn", timeout=5)
        return True
    except Exception:
        return False


def run(script, *args):
    script_path = os.path.join(SCRIPT_DIR, script)
    log(f"  run: {script} {' '.join(args)}")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [PYTHON, script_path, *args],
        cwd=SCRIPT_DIR,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.stdout:
        for line in result.stdout.splitlines():
            log(f"    {line}")
    if result.stderr:
        for line in result.stderr.splitlines():
            log(f"    ERR {line}")
    if result.returncode != 0:
        log(f"  {script} exited with code {result.returncode}")
        return False
    log(f"  {script} OK")
    return True


def main():
    log("===== Catchup =====")

    if not has_network():
        log("No internet access, skip.")
        return

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    md_path = os.path.join(MD_DIR, f"china_daily_{yesterday}.md")
    pdf_path = os.path.join(PDF_DIR, f"china_daily_{yesterday}.pdf")

    if not os.path.exists(md_path) or not os.path.exists(pdf_path):
        log(f"Yesterday ({yesterday}) not produced, backfilling scrape + convert...")
        run("scrape_cd.py", yesterday)
        run("convert_pdf.py", yesterday)
    else:
        log(f"Yesterday ({yesterday}) already produced, skip scrape/convert.")

    run("sync_zotero.py", yesterday)
    log("===== Catchup done =====")


if __name__ == "__main__":
    main()

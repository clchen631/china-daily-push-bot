import os
import re
import sys
import json
import hashlib
import time
import requests
from datetime import date, timedelta

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_ROOT = os.path.join(PROJECT_DIR, "..", "output")
SYNCED_FILE = os.path.join(PROJECT_DIR, "synced_zotero.json")

ZOTERO_API = "https://api.zotero.org"

RETRY_NETWORK_EXC = (
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
    requests.exceptions.SSLError,
)


def request_with_retry(request_fn, retries=3, delay=5, **kwargs):
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            return request_fn(**kwargs)
        except RETRY_NETWORK_EXC as e:
            last_exc = e
            if attempt < retries:
                print(f"    Network error ({type(e).__name__}) — retry {attempt}/{retries} in {delay}s")
                time.sleep(delay)
    raise last_exc


def load_env():
    env_path = os.path.join(PROJECT_DIR, ".env")
    env = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_synced():
    if os.path.exists(SYNCED_FILE):
        with open(SYNCED_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_synced(synced):
    with open(SYNCED_FILE, "w", encoding="utf-8") as f:
        json.dump(synced, f, ensure_ascii=False, indent=2)


def find_latest_pdf():
    pdf_dir = os.path.join(OUTPUT_ROOT, "pdf")
    if not os.path.isdir(pdf_dir):
        return None, None
    latest_date = None
    latest_file = None
    for fname in os.listdir(pdf_dir):
        m = re.match(r"china_daily_(\d{4}-\d{2}-\d{2})\.pdf$", fname)
        if m:
            d = m.group(1)
            if latest_date is None or d > latest_date:
                latest_date = d
                latest_file = os.path.join(pdf_dir, fname)
    return latest_date, latest_file


def zotero_post(path, payload, headers):
    headers = dict(headers)
    headers.setdefault("Zotero-API-Version", "3")
    resp = request_with_retry(
        requests.post,
        url=f"{ZOTERO_API}{path}",
        json=payload,
        headers=headers,
        timeout=30,
    )
    data = resp.json() if resp.text else {}
    if resp.status_code not in (200, 201, 204):
        msg = data.get("message", resp.text[:200])
        raise Exception(f"API error {resp.status_code}: {msg}")
    return resp, data


def zotero_post_form(path, data_str, headers):
    headers = dict(headers)
    headers.setdefault("Zotero-API-Version", "3")
    resp = request_with_retry(
        requests.post,
        url=f"{ZOTERO_API}{path}",
        data=data_str,
        headers=headers,
        timeout=30,
    )
    data = resp.json() if resp.text else {}
    if resp.status_code not in (200, 201, 204):
        msg = data.get("message", resp.text[:200])
        raise Exception(f"API error {resp.status_code}: {msg}")
    return resp, data


def md5_file(filepath):
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def create_collection(user_id, api_key, name, parent_key=None):
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = [{"name": name}]
    if parent_key:
        payload[0]["parentCollection"] = parent_key
    resp, data = zotero_post(f"/users/{user_id}/collections", payload, headers)
    if data.get("success") and "0" in data["success"]:
        return data["success"]["0"]
    existing = data.get("unchanged", {})
    if "0" in existing:
        return existing["0"]
    return None


def find_or_create_collection(user_id, api_key, name):
    headers = {"Authorization": f"Bearer {api_key}"}
    resp = request_with_retry(
        requests.get,
        url=f"{ZOTERO_API}/users/{user_id}/collections/top",
        headers=headers,
        timeout=15,
    )
    for col in resp.json():
        if col.get("data", {}).get("name") == name:
            return col["data"]["key"]
    return create_collection(user_id, api_key, name)


def delete_item(user_id, api_key, item_key, version):
    headers = {"Authorization": f"Bearer {api_key}", "Zotero-API-Version": "3"}
    resp = requests.delete(
        f"{ZOTERO_API}/users/{user_id}/items/{item_key}",
        headers={**headers, "If-Unmodified-Since-Version": str(version)},
        timeout=15,
    )
    return resp.status_code in (200, 204)


def get_item_version(user_id, api_key, item_key):
    headers = {"Authorization": f"Bearer {api_key}", "Zotero-API-Version": "3"}
    resp = requests.get(
        f"{ZOTERO_API}/users/{user_id}/items/{item_key}",
        headers=headers,
        timeout=15,
    )
    if resp.status_code == 200:
        return resp.json()["version"]
    return None


def upload_pdf(user_id, api_key, pdf_path, title, collection_key=None):
    print(f"  Uploading: {title} ({os.path.getsize(pdf_path) // 1024} KB)")
    headers = {"Authorization": f"Bearer {api_key}"}

    print("  Creating parent item...")
    if collection_key:
        print(f"    Collection: China Daily每日推送 ({collection_key})")
    payload = [{"itemType": "document", "title": title, "collections": [collection_key] if collection_key else []}]
    resp, data = zotero_post(f"/users/{user_id}/items", payload, headers)
    parent_key = data["success"]["0"]
    print(f"    Parent: {parent_key}")

    print("  Creating attachment...")
    payload = [{
        "itemType": "attachment",
        "parentItem": parent_key,
        "linkMode": "imported_file",
        "title": os.path.basename(pdf_path),
        "contentType": "application/pdf",
        "filename": os.path.basename(pdf_path),
    }]
    resp, data = zotero_post(f"/users/{user_id}/items", payload, headers)
    attach_key = data["success"]["0"]
    print(f"    Attachment: {attach_key}")

    print("  Requesting upload authorization...")
    filesize = os.path.getsize(pdf_path)
    filehash = md5_file(pdf_path)
    mtime = int(os.path.getmtime(pdf_path) * 1000)
    fname = os.path.basename(pdf_path)

    form_data = (
        f"md5={filehash}&filename={requests.utils.quote(fname)}"
        f"&filesize={filesize}&mtime={mtime}"
    )
    resp, data = zotero_post_form(
        f"/users/{user_id}/items/{attach_key}/file",
        form_data,
        {**headers, "If-None-Match": "*", "Content-Type": "application/x-www-form-urlencoded"},
    )

    if data.get("exists"):
        print("    File already exists on server, skipping upload.")
        return

    upload_url = data["url"]
    if "params" in data:
        params = data["params"]
        print("  Uploading file (params mode)...")
        files = {"file": (fname, open(pdf_path, "rb"), "application/pdf")}
        form = {p["name"]: p["value"] for p in params if "name" in p and "value" in p}
        files.update(form)
        resp = requests.post(upload_url, files=files, timeout=60)
    else:
        prefix = data.get("prefix", "")
        suffix = data.get("suffix", "")
        content_type = data.get("contentType", "application/pdf")
        print(f"  Uploading file ({filesize} bytes)...")
        with open(pdf_path, "rb") as f:
            body = prefix.encode("utf-8") + f.read() + suffix.encode("utf-8")
        resp = requests.post(upload_url, data=body, headers={"Content-Type": content_type}, timeout=60)

    if resp.status_code not in (200, 201):
        raise Exception(f"Upload failed: {resp.status_code} {resp.text[:200]}")

    print("  Registering upload...")
    upload_key = data["uploadKey"]
    resp, _ = zotero_post_form(
        f"/users/{user_id}/items/{attach_key}/file",
        f"upload={upload_key}",
        {**headers, "If-None-Match": "*", "Content-Type": "application/x-www-form-urlencoded"},
    )

    print(f"    Done!")


def main():
    env = load_env()
    user_id = env.get("ZOTERO_USER_ID")
    api_key = env.get("ZOTERO_API_KEY")

    if not user_id or not api_key:
        print("Error: ZOTERO_USER_ID or ZOTERO_API_KEY not found in .env")
        return

    if len(sys.argv) > 1:
        date_str = sys.argv[1]
        pdf_dir = os.path.join(OUTPUT_ROOT, "pdf")
        pdf_path = os.path.join(pdf_dir, f"china_daily_{date_str}.pdf")
        if not os.path.exists(pdf_path):
            print(f"PDF not found for {date_str}: {pdf_path}")
            return
    else:
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        pdf_path = os.path.join(OUTPUT_ROOT, "pdf", f"china_daily_{yesterday}.pdf")
        if not os.path.exists(pdf_path):
            print(f"No PDF for {yesterday}, skipping. (scrape may have failed last night)")
            return
        date_str = yesterday
        print(f"Auto-picked: china_daily_{date_str}.pdf")

    synced = load_synced()
    if date_str in synced:
        print(f"Already synced: china_daily_{date_str}.pdf")
        return

    print(f"Syncing: China Daily — {date_str}")

    collection_key = find_or_create_collection(user_id, api_key, "China Daily每日推送")
    print(f"Collection: China Daily每日推送 ({collection_key})")

    try:
        upload_pdf(user_id, api_key, pdf_path, f"China Daily — {date_str}", collection_key)
        synced.append(date_str)
        save_synced(synced)
        print(f"Sync complete! Open Zotero on your tablet to read.")
    except Exception as e:
        print(f"Sync failed: {e}")
        raise


if __name__ == "__main__":
    main()

import requests
import re
import os
import sys
import time
import json
from datetime import date
from urllib.parse import urlparse
from bs4 import BeautifulSoup

BASE_URL = "https://www.chinadaily.com.cn"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
}
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_ROOT = os.path.join(PROJECT_DIR, "..", "output")
ID_FILE = os.path.join(PROJECT_DIR, "scraped_ids.json")

SKIP_IMG_PATTERNS = [
    "subbutton.gif",
    "logo",
    "enapp.chinadaily",
    "openapp",
    "close@",
]

CHANNELS = [
    "/china",
    "/culture",
    "/world",
    "/regional",
]

CHANNEL_NAMES = {
    "/china": "China",
    "/culture": "Culture",
    "/world": "World",
    "/regional": "Regional",
}

ARTICLE_URL_RE = re.compile(r"/a/(\d{6})/(\d{2})/WS[a-f0-9]+\.html")


def fix_url(href):
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return BASE_URL + href
    return href


def should_skip_image(url):
    lower = url.lower()
    for pat in SKIP_IMG_PATTERNS:
        if pat in lower:
            return True
    return False


def download_image(img_url, save_dir, referer=None):
    img_url = fix_url(img_url)
    basename = os.path.basename(urlparse(img_url).path)
    if not basename:
        return None
    filepath = os.path.join(save_dir, basename)
    if os.path.exists(filepath):
        return basename
    try:
        resp = requests.get(img_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        resp.raise_for_status()
        os.makedirs(save_dir, exist_ok=True)
        with open(filepath, "wb") as f:
            f.write(resp.content)
        print(f"    [IMG] Downloaded: {basename} ({len(resp.content)} bytes)")
        return basename
    except Exception as e:
        print(f"    [IMG] Failed: {basename} - {e}")
        return None


def load_scraped_ids():
    if os.path.exists(ID_FILE):
        with open(ID_FILE, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return []


def save_scraped_ids(id_list):
    with open(ID_FILE, "w", encoding="utf-8") as f:
        json.dump(id_list, f, ensure_ascii=False, indent=2)


def extract_ws_id(article_url):
    m = re.search(r"WS([a-f0-9]+)\.html", article_url)
    return m.group(1) if m else None


def get_target_date():
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "latest":
            return None
        try:
            return date.fromisoformat(arg)
        except ValueError:
            print(f"Invalid date: {arg}, using today")
    return date.today()


def build_date_prefix(d):
    return f"/a/{d.strftime('%Y%m')}/{d.strftime('%d')}/"


def parse_channel_page(html):
    soup = BeautifulSoup(html, "lxml")
    links = set()
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if ARTICLE_URL_RE.search(href):
            links.add(fix_url(href))
    return list(links)


def fetch_article(article_url):
    try:
        resp = requests.get(article_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception:
        return None

    soup = BeautifulSoup(resp.content, "lxml")

    title = soup.select_one("h1")
    title = title.get_text(strip=True) if title else ""

    info = soup.select_one("span.info_l")
    info = " ".join(info.get_text().split()) if info else ""

    paragraphs = []
    content_div = soup.select_one("div#Content")
    if content_div:
        for p in content_div.select("p"):
            text = p.get_text(strip=True)
            if text:
                paragraphs.append(text)

    images = []
    if content_div:
        found_imgs = content_div.select("img")
        for img in found_imgs:
            src = img.get("src", "")
            if src and not should_skip_image(src):
                images.append(fix_url(src))
        if found_imgs and not images:
            print(f"    [IMG] All {len(found_imgs)} images filtered out")

    if not images:
        og = soup.select_one('meta[property="og:image"]') or soup.select_one('meta[name="shareImg"]')
        if og:
            src = og.get("content", "")
            if src and not should_skip_image(src):
                images.append(fix_url(src))
                print(f"    [IMG] Using cover image as fallback")

    return {
        "title": title,
        "info": info,
        "paragraphs": paragraphs,
        "images": images,
        "url": article_url,
    }


def generate_article_md(article, image_dir, img_dir_rel="../images"):
    lines = []
    lines.append(f"## {article['title']}")
    lines.append("")

    if article["info"]:
        lines.append(f"*{article['info']}*")
        lines.append("")

    for img_url in article["images"]:
        basename = download_image(img_url, image_dir, referer=article["url"])
        if basename:
            lines.append(f"![]({img_dir_rel}/{basename})")
            lines.append("")
        time.sleep(0.3)

    for para in article["paragraphs"]:
        lines.append(para)
        lines.append("")

    lines.append(f"> [{article['url']}]({article['url']})")
    lines.append("")
    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def generate_markdown(channel_groups, image_dir, target_date):
    scrape_time = date.today().isoformat()
    total = sum(len(articles) for articles in channel_groups.values())

    lines = []
    lines.append(f"# China Daily — {target_date.isoformat()}")
    lines.append("")
    lines.append(f"**Source:** {BASE_URL}")
    lines.append(f"**Scraped:** {scrape_time} 08:00")
    lines.append(f"**Articles:** {total}")
    lines.append("")
    lines.append("---")
    lines.append("")

    for channel, channel_name in CHANNEL_NAMES.items():
        articles = channel_groups.get(channel, [])
        if not articles:
            continue
        lines.append(f"## {channel_name}")
        lines.append("")
        for article in articles:
            lines.append(generate_article_md(article, image_dir))

    return "\n".join(lines)


def main():
    target_date = get_target_date()
    if target_date:
        date_prefix = build_date_prefix(target_date)
        print(f"Target date: {target_date.isoformat()} (today)")
    else:
        date_prefix = None
        print("Mode: latest — grabbing most recent articles")

    scraped_ids = load_scraped_ids()
    print(f"Loaded {len(scraped_ids)} scraped IDs.")

    channel_links = {}
    for channel in CHANNELS:
        url = BASE_URL + channel
        print(f"Fetching channel: {url}")
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            links = parse_channel_page(resp.content)
            print(f"  Found {len(links)} article links.")
            channel_links[channel] = links
        except Exception as e:
            print(f"  Failed to fetch {url}: {e}")
        time.sleep(0.5)

    all_links = set()
    for links in channel_links.values():
        all_links.update(links)

    if date_prefix:
        date_filtered = [l for l in all_links if date_prefix in l]
        skipped = len(all_links) - len(date_filtered)
        print(f"\nDate filter: kept {len(date_filtered)} / skipped {skipped} (not {target_date.isoformat()})")
        all_links = set(date_filtered)

    if not target_date and all_links:
        date_groups = {}
        for link in all_links:
            m = ARTICLE_URL_RE.search(link)
            if m:
                key = f"{m.group(1)}/{m.group(2)}"
                date_groups.setdefault(key, []).append(link)
        latest_key = max(date_groups.keys())
        target_date = date(int(latest_key[:4]), int(latest_key[:6]), int(latest_key[6:]))
        all_links = set(date_groups[latest_key])
        print(f"\nLatest date detected: {target_date.isoformat()} ({len(all_links)} links)")

    new_links = []
    for link in all_links:
        ws_id = extract_ws_id(link)
        if ws_id and ws_id not in scraped_ids:
            new_links.append(link)

    print(f"\nTotal links: {len(all_links)}, New: {len(new_links)}")

    if not new_links:
        print("No new articles found. Exiting.")
        return

    channel_groups = {}
    for link in new_links:
        channel = "unknown"
        for ch, ch_links in channel_links.items():
            if link in ch_links:
                channel = ch
                break
        channel_groups.setdefault(channel, []).append(link)

    articles_by_channel = {}
    total_fetched = 0
    for channel, art_urls in channel_groups.items():
        articles = []
        for i, art_url in enumerate(art_urls):
            total_fetched += 1
            print(f"Fetching [{total_fetched}/{len(new_links)}] [{CHANNEL_NAMES.get(channel, channel)}]: {art_url}")
            article = fetch_article(art_url)
            if article:
                articles.append(article)
                ws_id = extract_ws_id(art_url)
                if ws_id:
                    scraped_ids.append(ws_id)
            time.sleep(0.5)
        if articles:
            articles_by_channel[channel] = articles

    for ch, arts in articles_by_channel.items():
        print(f"  {CHANNEL_NAMES.get(ch, ch)}: {len(arts)} articles")

    if not articles_by_channel:
        print("All new articles failed to fetch. Exiting.")
        return

    md_dir = os.path.join(OUTPUT_ROOT, "md")
    image_dir = os.path.join(OUTPUT_ROOT, "images")
    os.makedirs(md_dir, exist_ok=True)

    md_filename = f"china_daily_{target_date.isoformat()}.md"
    md_path = os.path.join(md_dir, md_filename)

    md_content = generate_markdown(articles_by_channel, image_dir, target_date)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"Created {md_path}")

    save_scraped_ids(scraped_ids)
    print(f"Done! Output: {md_path}")


if __name__ == "__main__":
    main()

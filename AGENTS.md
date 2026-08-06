# AGENTS.md — China Daily Scraper

## Python environment

- Python 3.12 at `E:\Python\Python安装位置\python.exe`
- `python` / `python3` on PATH are **Microsoft Store stubs** — they silently do nothing
- Always invoke: `& "E:\Python\Python安装位置\python.exe" your_script.py`
- Required packages (already installed): `requests`, `beautifulsoup4`, `lxml`
- `pip` at `E:\Python\Python安装位置\Scripts\pip.exe`

## Project layout

| File | Purpose |
|---|---|---|
| `scrape_cd.py` | Main scraper — crawls 4 channel pages, picks 1 headline per channel, generates MD |
| `convert_pdf.py` | MD → A4 PDF converter (compresses referenced images only, cleans stale images) |
| `sync_zotero.py` | Uploads a given date's PDF to Zotero cloud (auto-syncs to tablet) |
| `catchup.py` | Backfill entry: scrape+convert yesterday if missing, then sync to Zotero |
| `run_scrape_convert.py` | Scheduler entry (21:00) — scrape today + convert |
| `scraped_ids.json` | Persistent dedup tracker (WS{ID} list) |
| `synced_zotero.json` | Tracks which dates have been synced to Zotero |
| `../output/images/` | Downloaded article images |
| `../output/md/` | Daily Markdown files |
| `../output/pdf/` | Daily A4 PDF files |
| `.env` | Zotero API credentials |

## Target site

- **Main site only**: `www.chinadaily.com.cn` (no paywall)
- 4 channel pages: `/china`, `/culture`, `/world`, `/regional`
- Article URL pattern: `/a/YYYYMM/DD/WS{ID}.html` (YYYYMM is 6 digits)

## Scraper architecture (`scrape_cd.py`)

- `fix_url(href)` — handles `//` protocol-relative URLs
- `should_skip_image(url)` — filters decorative images
- `download_image(img_url, save_dir)` — downloads to `images/`, skips if exists
- `load_scraped_ids()` / `save_scraped_ids()` — persistent dedup via JSON
- `extract_ws_id(url)` — extracts WS{ID} from article URL
- `parse_channel_page(html)` — extracts all article links from a channel page via regex
- `fetch_article(article_url)` — fetches title, info, paragraphs, images from article page
- `generate_markdown(channel_groups, image_dir)` — builds the output `.md` file grouped by channel
- `get_target_date()` — defaults to today, supports `--date YYYY-MM-DD` or `latest`
- `build_date_prefix(d)` — builds `/a/YYYYMM/DD/` for URL date filtering

### Date filtering

Articles are filtered by the date embedded in their URL (`/a/YYYYMM/DD/`). Default mode: scrape **today's** articles (runs at 21:00 when content is already published).

```
python scrape_cd.py              # scrape today
python scrape_cd.py 2026-05-01   # scrape specific date
python scrape_cd.py latest       # auto-detect latest date from channel pages
```

### Headline selection & dedup

`scraped_ids.json` stores a flat list of article WS{ID} strings. Each run:
1. Load the file (empty list if missing)
2. Collect article links from 4 channel pages, keeping page order
3. Filter by target date (default: today)
4. For each channel, walk candidates in order and pick the first article with ≥2 body paragraphs — that channel's headline (editors' pick). `MAX_PER_CHANNEL` (env `CD_MAX_PER_CHANNEL`, default 1) controls count per channel, capped at `MAX_TRIES_PER_CHANNEL` tries
5. Scrape selected articles, download images, append their IDs to `scraped_ids.json`
6. Generate `output/md/china_daily_{date}.md` with images in `output/images/`

## Output structure

```
output/
  images/
    69f5ca10a310d68600fcc3ae.jpeg
    ...
  md/
    china_daily_2026-05-02.md
  pdf/
    china_daily_2026-05-02.pdf
```

## MD output format

```markdown
# China Daily — 2026-05-02

**Source:** https://www.chinadaily.com.cn
**Scraped:** 2026-05-03 21:05
**Articles:** 4

---

## China

### Article Title

*Author | chinadaily.com.cn | Updated: date*

![](images/xxx.jpg)

Paragraph text...

> [https://www.chinadaily.com.cn/a/...](https://www.chinadaily.com.cn/a/...)

---
```

## PDF conversion (`convert_pdf.py`)

- Reads the target `output/md/china_daily_{date}.md` (latest if no arg)
- Compresses only images referenced by the MD to 150 DPI (max 1003px wide for A4 content area)
- Cleans `images/` + `images_72dpi/`: removes files not referenced by today's MD and older than 3 days
- Converts MD → styled HTML → A4 PDF using wkhtmltopdf
- A4 layout: 20mm margins, Microsoft YaHei 14pt body, 1.6 line-height
- Output: `output/pdf/china_daily_{date}.pdf`

## Zotero sync (`sync_zotero.py`)

- Reads `.env` for `ZOTERO_API_KEY` and `ZOTERO_USER_ID`
- Takes a date argument, or defaults to yesterday's PDF in `output/pdf/`
- Retries network requests 3x (5s apart) for flaky api.zotero.org connections
- Creates a document item + attachment in Zotero via Web API
- Uploads the PDF file to Zotero cloud storage
- Tracks synced dates in `synced_zotero.json` to prevent duplicates
- Zotero desktop/mobile apps auto-sync the uploaded PDF

## Backfill (`catchup.py`)

- Checks for internet access first (5s timeout), skips if offline
- If yesterday's `md`/`pdf` are missing: runs `scrape_cd.py <yesterday>` + `convert_pdf.py <yesterday>`
- Then runs `sync_zotero.py <yesterday>` (idempotent — already-synced dates skip)
- Safe to trigger repeatedly (login, network events): only the first run does real work

## Timed execution

Use Windows Task Scheduler. Both tasks allow battery, StartWhenAvailable, IgnoreNew concurrency:

| Task | Trigger | Action |
|---|---|---|
| Scrape & Convert | Daily at 21:00 | `cmd.exe /c "...\run_scrape_convert.py"` |
| Catchup | Daily 09:00, at logon, on network connect (Event 10000) | `cmd.exe /c "...\catchup.py"` |

## Commands

```powershell
# Run the scraper (default: today)
& "E:\Python\Python安装位置\python.exe" scrape_cd.py

# Run with specific date
& "E:\Python\Python安装位置\python.exe" scrape_cd.py 2026-05-01

# Auto-detect latest date
& "E:\Python\Python安装位置\python.exe" scrape_cd.py latest

# Convert latest MD to PDF
& "E:\Python\Python安装位置\python.exe" convert_pdf.py

# Sync a specific date's PDF to Zotero (default: yesterday)
& "E:\Python\Python安装位置\python.exe" sync_zotero.py 2026-05-02

# Backfill: scrape+convert yesterday if missing, then sync
& "E:\Python\Python安装位置\python.exe" catchup.py

# Install missing packages
& "E:\Python\Python安装位置\Scripts\pip.exe" install requests beautifulsoup4 lxml markdown pdfkit pillow
```

## Known issues

- Output path contains Unicode — some terminals may garble it but filesystem handles it fine
- First run after clearing `scraped_ids.json` only scrapes the target date's articles (via date filtering)
- Image CDN (`img2.chinadaily.com.cn`) requires minimal User-Agent to serve images

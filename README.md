# China Daily Push Bot

> 自动抓取 China Daily 当日文章，转为 A4 PDF，推送到 Zotero 云端，同步至平板阅读。
> Automatically scrape daily articles from China Daily, convert to A4 PDF, upload to Zotero cloud, and sync to your tablet for reading.

---

## 功能 / Features

- **每日抓取 / Daily Scraping** — 自动从 `china`、`culture`、`world`、`regional` 四个频道抓取当日文章
- **Markdown 生成 / Markdown Output** — 按频道分组，配图完整，生成排版美观的 Markdown 文件
- **A4 PDF 转换 / A4 PDF Conversion** — 14pt Microsoft YaHei 字体，150 DPI 配图，A4 纸张优化
- **Zotero 云端同步 / Zotero Cloud Sync** — PDF 自动上传至 Zotero，平板/手机自动同步到手边阅读
- **智能去重 / Smart Dedup** — 基于文章 URL 的持久化去重，不会重复抓取
- **定时任务 / Scheduled Automation** — 搭配 Windows Task Scheduler，全自动运行

---

## 工作流程 / How It Works

```
21:00  ──▶  scrape_convert.bat  ──▶  抓取文章 → 下载配图 → 生成 MD → 转 A4 PDF
09:00  ──▶  sync_zotero.bat     ──▶  查找最新 PDF → 上传到 Zotero → 平板自动同步
```

---

## 项目结构 / Project Structure

```
├── code/
│   ├── scrape_cd.py          # 抓取文章 → 生成 MD / Scrape articles → MD
│   ├── convert_pdf.py        # MD → A4 PDF 转换 / MD → A4 PDF converter
│   ├── sync_zotero.py        # 上传 PDF 到 Zotero / Upload PDF to Zotero
│   ├── scrape_convert.bat    # 抓取+转换 定时入口 (21:00) / Scrape+Convert scheduler
│   └── sync_zotero.bat       # Zotero 同步 定时入口 (09:00) / Zotero sync scheduler
├── .env.example              # Zotero 凭证模板 / Zotero credentials template
├── output/
│   ├── images/               # 原始配图 / Original images
│   ├── md/                   # 每日 Markdown 文件 / Daily Markdown files
│   └── pdf/                  # 每日 A4 PDF 文件 / Daily A4 PDF files
└── README.md
```

---

## 环境要求 / Requirements

- **Python** 3.9+
- **wkhtmltopdf** — 下载地址: https://wkhtmltopdf.org/downloads.html
- Python 包: `requests` `beautifulsoup4` `lxml` `markdown` `pdfkit` `pillow`

```bash
pip install requests beautifulsoup4 lxml markdown pdfkit pillow
```

---

## 快速开始 / Quick Start

### 1. 克隆仓库 / Clone

```bash
git clone https://github.com/YOUR_USERNAME/china-daily-push-bot.git
cd china-daily-push-bot
```

### 2. 安装依赖 / Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. 配置 Zotero / Configure Zotero

复制 `.env.example` 为 `.env`，填写 Zotero API 凭证：

```env
ZOTERO_USER_ID=your_user_id
ZOTERO_API_KEY=your_api_key
```

> 在 https://www.zotero.org/settings/keys 创建 API Key

### 4. 修改 wkhtmltopdf 路径 / Update wkhtmltopdf Path

在 `code/convert_pdf.py` 中修改 `WKHTMLTOPDF_PATH` 为你的安装路径：

```python
WKHTMLTOPDF_PATH = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
```

### 5. 手动运行 / Manual Run

```bash
# 抓取今日文章
python code/scrape_cd.py

# 抓取指定日期
python code/scrape_cd.py 2026-05-01

# 自动探测最新日期
python code/scrape_cd.py latest

# 转换最新 MD 为 PDF
python code/convert_pdf.py

# 同步最新 PDF 到 Zotero
python code/sync_zotero.py
```

---

## 定时任务 / Windows Task Scheduler

用两条定时任务实现全自动：

| 任务 / Task | 时间 / Time | 执行 / Action |
|---|---|---|
| Scrape & Convert | 每天 21:00 | `cmd.exe /c "path\to\code\scrape_convert.bat"` |
| Zotero Sync | 每天 09:00 | `cmd.exe /c "path\to\code\sync_zotero.bat"` |

**创建步骤 / Setup Steps:**

1. 打开「任务计划程序」/ Open Task Scheduler
2. 「创建基本任务」→ 名称填 `ChinaDaily-Scrape`
3. 触发器：每天 21:00 / Trigger: Daily at 21:00
4. 操作：启动程序，程序填 `cmd.exe`，参数填 `/c "E:\path\to\code\scrape_convert.bat"`
5. 勾选「不管用户是否登录都要运行」和「使用最高权限运行」
6. 同样步骤创建 `ChinaDaily-Sync`（09:00，执行 `sync_zotero.bat`）

---

## 抓取逻辑 / Scraping Architecture

```
频道页 (china/culture/world/regional)
    │  提取文章链接 (regex: /a/YYYYMM/DD/WS{ID}.html)
    │  按日期过滤 (默认: 今天)
    │  去重检查 (scraped_ids.json)
    ▼
文章页
    │  提取标题、作者、正文
    │  下载配图 (自动过滤 Logo/装饰图)
    │  附录 og:image 兜底
    ▼
Markdown 文件 (output/md/china_daily_YYYY-MM-DD.md)
    │  按频道分组
    │  图片引用本地路径
    ▼
PDF 文件 (output/pdf/china_daily_YYYY-MM-DD.pdf)
    │  图片压缩至 150 DPI
    │  A4 纸张 + Microsoft YaHei 14pt
    │  wkhtmltopdf 渲染
    ▼
Zotero 云端 (api.zotero.org)
    │  创建文档条目 + PDF 附件
    │  上传至 Zotero 存储
    │  synced_zotero.json 防重复
    ▼
平板 / 手机自动同步 ☁️
```

---

## 许可 / License

MIT

---

## 免责声明 / Disclaimer

本项目仅用于个人学习与阅读目的。所有内容版权归 China Daily (www.chinadaily.com.cn) 所有。请合理使用，勿用于商业用途。

This project is for personal study and reading purposes only. All content is copyrighted by China Daily (www.chinadaily.com.cn). Please use responsibly and do not use for commercial purposes.

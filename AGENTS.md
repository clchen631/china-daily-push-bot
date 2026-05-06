# China Daily Push Bot

自动抓取 [China Daily](https://www.chinadaily.com.cn) 当日文章，转为 A4 PDF，推送到 Zotero 云端同步至平板阅读。

## 每天自动发生

```
21:00  →  scrape_convert.bat  →  抓取 china/culture/world/regional 当日文章 + 转 PDF
09:00  →  sync_zotero.bat     →  把最新的 PDF 上传到 Zotero，平板自动同步
```

## 项目结构

```
China Daily Push Bot/
├── code/                     所有程序和配置文件
│   ├── scrape_cd.py          抓取文章 → 生成 MD
│   ├── convert_pdf.py        MD → A4 PDF（150 DPI，14pt 字体）
│   ├── sync_zotero.py        上传 PDF 到 Zotero
│   ├── scrape_convert.bat    Windows Task Scheduler 入口 (21:00)
│   ├── sync_zotero.bat       Windows Task Scheduler 入口 (09:00)
│   └── .env                  Zotero 凭证（USER_ID + API_KEY）
└── output/                   所有产出
    ├── images/               配图原文件
    ├── md/                   Markdown 文件
    └── pdf/                  A4 PDF 文件
```

## 依赖

- Python 3.12: `E:\Python\Python安装位置\python.exe`
- `requests`, `beautifulsoup4`, `lxml`, `markdown`, `pdfkit`, `pillow`
- `wkhtmltopdf`: `D:\tools\wkhtmltopdf\bin\wkhtmltopdf.exe`

## Windows 任务计划程序

两条定时任务，均用 `cmd.exe` 执行：

| 任务 | 时间 | 命令 |
|---|---|---|
| 抓取+转换 | 每天 21:00 | `cmd.exe /c "E:\桌面\China Daily Push Bot\code\scrape_convert.bat"` |
| 推送到 Zotero | 每天 09:00 | `cmd.exe /c "E:\桌面\China Daily Push Bot\code\sync_zotero.bat"` |

勾选「错过后立即启动」可应对关机导致错过触发。

## 手动运行

```powershell
& "E:\Python\Python安装位置\python.exe" "E:\桌面\China Daily Push Bot\code\scrape_cd.py"
& "E:\Python\Python安装位置\python.exe" "E:\桌面\China Daily Push Bot\code\convert_pdf.py"
& "E:\Python\Python安装位置\python.exe" "E:\桌面\China Daily Push Bot\code\sync_zotero.py"
```

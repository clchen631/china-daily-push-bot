import os
import re
import sys
import time
import markdown
import pdfkit
from PIL import Image

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_ROOT = os.path.join(PROJECT_DIR, "..", "output")

WKHTMLTOPDF_PATH = r"D:\tools\wkhtmltopdf\bin\wkhtmltopdf.exe"

A4_CONTENT_WIDTH_MM = 170
DPI = 150
MAX_IMG_WIDTH_PX = int(A4_CONTENT_WIDTH_MM / 25.4 * DPI)

CSS = """
@page {
  size: A4;
  margin: 20mm 20mm 20mm 20mm;
}

body {
  font-family: "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", sans-serif;
  font-size: 14pt;
  line-height: 1.6;
  color: #222;
}

h1 {
  font-size: 24pt;
  font-weight: 700;
  margin-top: 0;
  margin-bottom: 4mm;
  padding-bottom: 2mm;
  border-bottom: 1.5pt solid #003366;
  color: #003366;
}

h2 {
  font-size: 18pt;
  font-weight: 700;
  margin-top: 6mm;
  margin-bottom: 3mm;
  color: #003366;
}

h3 {
  font-size: 16pt;
  font-weight: 700;
  margin-top: 5mm;
  margin-bottom: 2mm;
}

p {
  margin: 0 0 1.2em 0;
  text-align: justify;
}

em {
  font-style: italic;
  color: #555;
  font-size: 12pt;
}

blockquote {
  margin: 3mm 0;
  padding: 2mm 4mm;
  border-left: 2pt solid #ccc;
  color: #888;
  font-size: 11pt;
  word-break: break-all;
}

img {
  display: block;
  width: 100%;
  height: auto;
  margin: 3mm 0;
}

hr {
  border: none;
  border-top: 0.5pt solid #ddd;
  margin: 5mm 0;
}

strong {
  color: #003366;
}
"""


def find_latest_output():
    md_dir = os.path.join(OUTPUT_ROOT, "md")
    if not os.path.isdir(md_dir):
        return None, None
    latest_date = None
    latest_file = None
    for fname in os.listdir(md_dir):
        m = re.match(r"china_daily_(\d{4}-\d{2}-\d{2})\.md$", fname)
        if m:
            d = m.group(1)
            if latest_date is None or d > latest_date:
                latest_date = d
                latest_file = os.path.join(md_dir, fname)
    return latest_date, latest_file


def referenced_images(md_path):
    refs = set()
    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()
    for m in re.finditer(r"!\[\]\(\.\./images/([^)]+)\)", content):
        refs.add(os.path.basename(m.group(1).strip()))
    return refs


def compress_images(src_dir, dst_dir, max_width, quality=65, only_names=None):
    os.makedirs(dst_dir, exist_ok=True)
    for fname in os.listdir(src_dir):
        if only_names is not None and fname not in only_names:
            continue
        src_path = os.path.join(src_dir, fname)
        dst_fname = os.path.splitext(fname)[0] + ".jpg"
        dst_path = os.path.join(dst_dir, dst_fname)
        if not os.path.isfile(src_path):
            continue
        try:
            with Image.open(src_path) as img:
                if img.mode in ("RGBA", "P", "LA"):
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    if img.mode == "P":
                        img = img.convert("RGBA")
                    bg.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
                    img = bg
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                w, h = img.size
                if w > max_width:
                    ratio = max_width / w
                    img = img.resize((max_width, int(h * ratio)), Image.LANCZOS)
                img.save(dst_path, "JPEG", quality=quality, optimize=True)
                src_kb = os.path.getsize(src_path) // 1024
                dst_kb = os.path.getsize(dst_path) // 1024
                print(f"  {fname} -> {dst_fname} ({w}x{h}, {src_kb}KB -> {dst_kb}KB)")
        except Exception as e:
            print(f"  Skip: {fname} ({e})")


def cleanup_images(md_path, src_dir, dst_dir, keep_days=3):
    ref_bases = {os.path.splitext(f)[0] for f in referenced_images(md_path)}
    threshold = time.time() - keep_days * 86400
    removed = 0
    for d in (src_dir, dst_dir):
        if not os.path.isdir(d):
            continue
        for fname in os.listdir(d):
            fp = os.path.join(d, fname)
            if not os.path.isfile(fp):
                continue
            if os.path.splitext(fname)[0] in ref_bases:
                continue
            try:
                if os.path.getmtime(fp) < threshold:
                    os.remove(fp)
                    removed += 1
            except OSError:
                pass
    if removed:
        print(f"Cleaned {removed} stale images (older than {keep_days} days).")


def md_to_html(md_path, img_rel="images", base_dir=None):
    with open(md_path, "r", encoding="utf-8") as f:
        md_content = f.read()

    md_content = re.sub(r"!\[\]\(\.\./images/", f"![]({img_rel}/", md_content)
    md_content = re.sub(r"\.(png|jpeg|gif|webp)\)", ".jpg)", md_content)

    heading_re = re.compile(r"^## (.+)$", re.MULTILINE)
    md_content = heading_re.sub(r"### \1", md_content)

    channel_re = re.compile(r"^## (China|Culture|World|Regional)$", re.MULTILINE)
    md_content = channel_re.sub(r"## \1", md_content)

    body = markdown.Markdown(extensions=["extra"]).convert(md_content)
    doc_title = os.path.basename(md_path).replace(".md", "").replace("china_daily_", "China Daily ")
    base_tag = f'<base href="{base_dir.replace(chr(92), "/")}/">' if base_dir else ""
    doc_css = f'<style>{CSS}</style>'
    template = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        f'<meta charset="utf-8">\n{base_tag}\n<title>{doc_title}</title>\n{doc_css}\n'
        "</head>\n<body>\n{body}\n</body>\n</html>"
    )
    return template.replace("{body}", body)


def main():
    if len(sys.argv) > 1:
        date_str = sys.argv[1]
        md_dir = os.path.join(OUTPUT_ROOT, "md")
        md_file = os.path.join(md_dir, f"china_daily_{date_str}.md")
        if not os.path.exists(md_file):
            print(f"No MD found for {date_str}: {md_file}")
            return
    else:
        date_str, md_file = find_latest_output()
        if not date_str:
            print("No output found in output/md/")
            return
        print(f"Auto-picked: china_daily_{date_str}.md")

    print(f"Processing: china_daily_{date_str}.md")
    print(f"  A4 content width: {A4_CONTENT_WIDTH_MM}mm ({MAX_IMG_WIDTH_PX}px @ {DPI}DPI)")

    src_img_dir = os.path.join(OUTPUT_ROOT, "images")
    dst_img_dir = os.path.join(OUTPUT_ROOT, "images_72dpi")

    if os.path.isdir(src_img_dir):
        refs = referenced_images(md_file)
        print(f"Compressing {len(refs)} referenced images...")
        compress_images(src_img_dir, dst_img_dir, MAX_IMG_WIDTH_PX, only_names=refs)
        img_rel = "images_72dpi"
    else:
        print("No images to compress.")
        img_rel = "images"

    print("Generating HTML...")
    html = md_to_html(md_file, img_rel=img_rel, base_dir=OUTPUT_ROOT)

    pdf_dir = os.path.join(OUTPUT_ROOT, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    pdf_path = os.path.join(pdf_dir, f"china_daily_{date_str}.pdf")
    print(f"Rendering PDF...")

    config = pdfkit.configuration(wkhtmltopdf=WKHTMLTOPDF_PATH)
    options = {
        "page-size": "A4",
        "margin-top": "20mm",
        "margin-right": "20mm",
        "margin-bottom": "20mm",
        "margin-left": "20mm",
        "encoding": "UTF-8",
        "no-outline": None,
        "enable-local-file-access": None,
    }
    pdfkit.from_string(html, pdf_path, options=options, configuration=config)

    pdf_kb = os.path.getsize(pdf_path) // 1024
    print(f"Done: china_daily_{date_str}.pdf ({pdf_kb} KB)")

    cleanup_images(md_file, src_img_dir, dst_img_dir, keep_days=3)


if __name__ == "__main__":
    main()

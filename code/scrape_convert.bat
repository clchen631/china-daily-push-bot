@echo off
chcp 65001 >nul
set py=E:\Python\Python安装位置\python.exe
set dir=E:\桌面\China Daily Push Bot\code
set log=E:\桌面\China Daily Push Bot\output\logs\scrape_convert.log

echo [%date% %time%] ===== Scrape & Convert =====

echo [%date% %time%] Step 1/2: Scraping today's articles...
pushd "%dir%"
"%py%" "%dir%\scrape_cd.py" >> "%log%" 2>&1
popd

echo [%date% %time%] Step 2/2: Converting to PDF...
pushd "%dir%"
"%py%" "%dir%\convert_pdf.py" >> "%log%" 2>&1
popd

echo [%date% %time%] ===== Done =====

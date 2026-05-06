@echo off
chcp 65001 >nul
set py=E:\Python\Python安装位置\python.exe
set dir=E:\桌面\China Daily Push Bot\code
set log=E:\桌面\China Daily Push Bot\output\logs\sync_zotero.log

echo [%date% %time%] ===== Zotero Sync =====
pushd "%dir%"
"%py%" "%dir%\sync_zotero.py" >> "%log%" 2>&1
popd
echo [%date% %time%] ===== Done =====

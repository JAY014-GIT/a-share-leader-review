@echo off
chcp 65001 >nul
python -m http.server 8000 -d docs
pause

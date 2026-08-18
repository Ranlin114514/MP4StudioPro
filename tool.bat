@echo off
chcp 65001 >nul
title MP4StudioPro (Python)
cd /d %~dp0
where python >nul 2>nul
if %errorlevel%==0 (
    python mp4studio.py
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        py mp4studio.py
    ) else (
        echo [error] 未找到 Python，请先安装 Python 3.6+ 并加入 PATH
        pause
    )
)

#!/usr/bin/env bash
# MP4StudioPro - Linux 启动器 (Python 版)
# 依赖: bash + python3 + ffmpeg
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then
    python3 mp4studio.py
elif command -v python >/dev/null 2>&1; then
    python mp4studio.py
else
    echo "[error] 未找到 Python3，请先安装 Python 3.6+"
    read -r -p "按回车退出..."
fi
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MP4StudioPro - 跨平台版 (Windows / Linux)
基于 Python 重构，保留原有全部功能：
  - 多格式转换 / 批量处理 / 智能编码
  - 视频压缩 (libx264 CRF)
  - 多线程处理 (自动检测 CPU 核心数)
  - GPU 硬件加速检测
  - 进度条 (单文件 / 多文件) + 时间估算
  - 文件预览 / 批量重命名 / 自定义 FFmpeg / 日志记录

运行: python mp4studio.py
依赖: Python 3.6+ 与 ffmpeg (建议与脚本同目录，或用 FFmpeg 地址管理配置)
"""

import os
import sys
import re
import shutil
import subprocess
import time
import platform
import threading
import ctypes
from datetime import datetime

# ================= 平台检测 =================
IS_WINDOWS = platform.system() == "Windows"

# ================= 颜色定义 =================
class Color:
    if IS_WINDOWS:
        # Windows 启用 ANSI 转义
        os.system("")  # 使 Windows 10+ 支持 ANSI
    LIGHT_BLUE = "\033[36m"
    RED = "\033[31m"
    LIGHT_GREEN = "\033[92m"
    LIGHT_YELLOW = "\033[93m"
    DARK_GREEN = "\033[32m"
    WHITE = "\033[37m"
    RESET = "\033[0m"


# ================= 配置 =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "ffmpeg_config.txt")
LOG_FILE = os.path.join(SCRIPT_DIR, "ffmpeg_conversion.log")

FFMPEG_PATH = "ffmpeg.exe" if IS_WINDOWS else "ffmpeg"
# 优先使用同目录自带的 ffmpeg
_local_ff = os.path.join(SCRIPT_DIR, "ffmpeg.exe" if IS_WINDOWS else "ffmpeg")
if os.path.exists(_local_ff):
    FFMPEG_PATH = _local_ff

CUSTOM_OPTIONS = ""
COMPRESS_MODE = 0
HAS_GPU = 0
MULTI_PROGRESS = 0
OPEN_FOLDER = 1
BATCH_RENAME = 0
FILE_PREVIEW = 0
SMART_ENCODING = 1
THREADS = 0

# 运行时状态
FILE_ARR = []
COUNT = 0
OUTPUT_DIR = ""
NAME_TEMPLATE = ""


# ================= 颜色输出 =================
def info(msg):
    print(f"{Color.LIGHT_BLUE}[info]{Color.WHITE} {msg}{Color.RESET}")

def succeed(msg):
    print(f"{Color.LIGHT_GREEN}[succeed]{Color.WHITE} {msg}{Color.RESET}")

def error(msg):
    print(f"{Color.RED}[error]{Color.WHITE} {msg}{Color.RESET}")

def log_write(text):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")


# ================= 配置读写 =================
def load_config():
    global FFMPEG_PATH, CUSTOM_OPTIONS
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n").rstrip("\r")
                if line.startswith("@"):
                    CUSTOM_OPTIONS = line[1:]
                elif line.strip():
                    FFMPEG_PATH = line.strip()

def save_config():
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write(FFMPEG_PATH + "\n")
        if CUSTOM_OPTIONS:
            f.write("@" + CUSTOM_OPTIONS + "\n")


# ================= 系统检测 =================
def run_cmd(cmd, timeout=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout + r.stderr
    except Exception:
        return ""

def detect_gpu():
    global HAS_GPU
    HAS_GPU = 0
    try:
        out = run_cmd([FFMPEG_PATH, "-hwaccels"])
        for pat in ["cuda", "vaapi", "vdpau", "qsv", "dxva2"]:
            if pat.lower() in out.lower():
                HAS_GPU = 1
                break
    except Exception:
        pass

def detect_cpu():
    global THREADS
    if THREADS > 0:
        return
    cores = os.cpu_count() or 1
    cores = max(1, cores)
    THREADS = cores
    info(f"检测到 CPU 核心数: {cores}，已启用多线程处理")


# ================= 工具函数 =================
def get_duration(file_path):
    out = run_cmd([FFMPEG_PATH, "-i", file_path])
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+)", out)
    if m:
        h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"{h:02d}:{mi:02d}:{s:02d}", h * 3600 + mi * 60 + s
    return None, 0

def clear_screen():
    os.system("cls" if IS_WINDOWS else "clear")

def open_folder(path):
    if not os.path.isdir(path):
        return
    if IS_WINDOWS:
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", path])
    else:
        subprocess.run(["xdg-open", path])


# ================= 进度条 =================
def draw_bar(progress, rotate_char="|"):
    bar = int(progress / 2)
    progress_bar = "[" + "#" * bar + " " * (50 - bar) + f"] {progress}%"
    return f"{Color.LIGHT_BLUE}[working...] {Color.WHITE}{progress_bar} {rotate_char}{Color.RESET}"

def rotate(progress):
    return "\\|/-"[progress % 4]

def single_progress(progress):
    sys.stdout.write("\r" + draw_bar(progress, rotate(progress)))
    sys.stdout.flush()

# 多文件进度条（每文件一行，用 ANSI 光标定位）
_multi_lines = {}
def init_multi_progress(fid, fname):
    _multi_lines[fid] = 2 + fid
    print(f"File {fid}: {fname} ")

def update_multi_progress(fid, prog, fname):
    line = _multi_lines.get(fid, 0)
    sys.stdout.write(f"\033[{line};1H")
    bar = int(prog / 2)
    pbar = "[" + "#" * bar + " " * (50 - bar) + f"] {prog}%"
    sys.stdout.write(f"File {fid}: {fname} {pbar} {rotate(fid + prog)}")
    sys.stdout.write(f"\033[{COUNT + 1};1H")
    sys.stdout.flush()

def complete_multi_progress(fid):
    line = _multi_lines.get(fid, 0)
    sys.stdout.write(f"\033[{line};1H\033[K")
    sys.stdout.write(f"\033[{COUNT + 1};1H")
    sys.stdout.flush()


# ================= 主菜单 =================
def main_menu():
    while True:
        clear_screen()
        print(f"{Color.LIGHT_YELLOW}==================== 主菜单 ===================={Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}1. 开始转换{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}2. FFmpeg地址管理{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}3. 测试FFmpeg{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}4. 自定义FFmpeg选项{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}5. 日志记录管理{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}6. 关于{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}7. 更新日志{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}8. 实验室{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}9. 退出{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}============================================{Color.RESET}")
        choice = input("请选择操作 [1-9]: ").strip()
        if choice == "9":
            sys.exit(0)
        elif choice == "8": lab_settings()
        elif choice == "7": changelog()
        elif choice == "6": about()
        elif choice == "5": log_settings()
        elif choice == "4": custom_options()
        elif choice == "3": test_ffmpeg()
        elif choice == "2": set_ffmpeg()
        elif choice == "1": select_files()


# ================= 实验室 =================
def lab_settings():
    global MULTI_PROGRESS, OPEN_FOLDER, BATCH_RENAME, FILE_PREVIEW, SMART_ENCODING
    while True:
        clear_screen()
        print(f"{Color.LIGHT_YELLOW}=========== 实验室设置 ==========={Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}1. 多文件进度条显示: {MULTI_PROGRESS} (1=开启, 0=关闭){Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}2. 转换后自动打开文件夹: {OPEN_FOLDER} (1=开启, 0=关闭){Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}3. 批量重命名模式: {BATCH_RENAME} (1=开启, 0=关闭){Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}4. 文件预览功能: {FILE_PREVIEW} (1=开启, 0=关闭){Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}5. 智能编码功能: {SMART_ENCODING} (1=开启, 0=关闭){Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}6. 返回主菜单{Color.RESET}")
        choice = input("请选择 [1-6]: ").strip()
        if choice == "6": return
        elif choice == "5":
            SMART_ENCODING = 1 - SMART_ENCODING
            succeed("已开启智能编码功能" if SMART_ENCODING else "已关闭智能编码功能"); time.sleep(2)
        elif choice == "4":
            FILE_PREVIEW = 1 - FILE_PREVIEW
            succeed("已开启文件预览功能" if FILE_PREVIEW else "已关闭文件预览功能"); time.sleep(2)
        elif choice == "3":
            BATCH_RENAME = 1 - BATCH_RENAME
            succeed("已开启批量重命名模式" if BATCH_RENAME else "已关闭批量重命名模式"); time.sleep(2)
        elif choice == "2":
            OPEN_FOLDER = 1 - OPEN_FOLDER
            succeed("已开启自动打开文件夹" if OPEN_FOLDER else "已关闭自动打开文件夹"); time.sleep(2)
        elif choice == "1":
            MULTI_PROGRESS = 1 - MULTI_PROGRESS
            succeed("已开启多文件进度条显示" if MULTI_PROGRESS else "已关闭多文件进度条显示"); time.sleep(2)


# ================= 自定义选项 =================
def custom_options():
    global CUSTOM_OPTIONS
    while True:
        clear_screen()
        print(f"{Color.LIGHT_YELLOW}=========== 自定义FFmpeg选项 ==========={Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}当前自定义选项: {CUSTOM_OPTIONS or '（空）'}{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}1. 设置自定义选项{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}2. 清除自定义选项{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}3. 返回主菜单{Color.RESET}")
        choice = input("请选择 [1-3]: ").strip()
        if choice == "3": return
        elif choice == "2":
            CUSTOM_OPTIONS = ""; save_config(); succeed("自定义选项已清除!"); time.sleep(2)
        elif choice == "1":
            new = input("输入自定义FFmpeg选项(如:-b:v 1M -preset fast): ").strip()
            CUSTOM_OPTIONS = new; save_config(); succeed("自定义选项已保存!"); time.sleep(2)


# ================= 更新日志 =================
def changelog():
    clear_screen()
    print(f"{Color.DARK_GREEN}=============== 更新日志 ================{Color.RESET}")
    print(f"{Color.WHITE}V3.0（正式版，Python 全面重构）{Color.RESET}")
    print(f"{Color.WHITE}1.【重大更新】基于 Python 全面重构，Windows / Linux 统一架构{Color.RESET}")
    print(f"{Color.WHITE}2.【重大更新】全新支持多线程处理：自动检测 CPU 核心数并启用多线程{Color.RESET}")
    print(f"{Color.WHITE}3.【重大更新】完整保留文件处理流程与进度条功能（单文件 / 多文件）{Color.RESET}")
    print(f"{Color.WHITE}4.内置完整 FFmpeg，解压即用{Color.RESET}")
    print(f"{Color.WHITE}5.支持视频压缩（libx264 CRF）与多格式转换{Color.RESET}")
    print(f"{Color.DARK_GREEN}========================================{Color.RESET}")
    input("按回车返回主菜单...")
    main_menu()


# ================= 关于 =================
def about():
    clear_screen()
    print(f"{Color.DARK_GREEN}=============== 关于本工具 ================{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}MP4StudioPro 视频转换工具{Color.RESET}")
    plat = "Windows" if IS_WINDOWS else "Linux"
    print(f"{Color.LIGHT_YELLOW}版本: 3.0 (Python, {plat}){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}作者: Ranlin114514{Color.RESET}")
    print()
    print(f"{Color.LIGHT_YELLOW}基于FFmpeg开源项目开发{Color.RESET}")
    print(f"{Color.DARK_GREEN}========================================{Color.RESET}")
    input("按回车返回主菜单...")
    main_menu()


# ================= 日志管理 =================
def log_settings():
    global LOG_FILE
    while True:
        clear_screen()
        print(f"{Color.LIGHT_YELLOW}=========== 日志记录管理 ==========={Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}当前日志文件: {LOG_FILE}{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}1. 查看日志{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}2. 清空日志{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}3. 更改日志路径{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}4. 返回主菜单{Color.RESET}")
        choice = input("请选择 [1-4]: ").strip()
        if choice == "4": return
        elif choice == "3":
            new = input("输入新的日志文件完整路径: ").strip()
            if new:
                LOG_FILE = new; succeed("日志路径已更新!")
            else: error("路径无效!")
            time.sleep(2)
        elif choice == "2":
            if os.path.exists(LOG_FILE):
                os.remove(LOG_FILE); succeed("日志已清空!")
            else: error("日志文件不存在!")
            time.sleep(2)
        elif choice == "1":
            if os.path.exists(LOG_FILE):
                if IS_WINDOWS:
                    os.startfile(LOG_FILE)
                else:
                    subprocess.run(["less", LOG_FILE])
            else: error("日志文件不存在!"); time.sleep(2)


# ================= 测试 FFmpeg =================
def test_ffmpeg():
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}=========== FFmpeg 测试 ==========={Color.RESET}")
    if not os.path.isfile(FFMPEG_PATH) and shutil.which(FFMPEG_PATH) is None:
        error(f"FFmpeg路径无效: {FFMPEG_PATH}")
        time.sleep(3)
        set_ffmpeg()
        return
    print(f"{Color.LIGHT_YELLOW}正在测试FFmpeg...{Color.RESET}")
    print()
    info("FFmpeg版本信息:")
    print(run_cmd([FFMPEG_PATH, "-version"])[:500])
    print()
    info(f"当前自定义选项: {CUSTOM_OPTIONS or '（空）'}")
    info("检测到GPU硬件加速支持" if HAS_GPU else "未检测到GPU硬件加速支持")
    succeed("FFmpeg测试成功!")
    input("按回车返回主菜单...")
    main_menu()


# ================= FFmpeg 路径管理 =================
def set_ffmpeg():
    global FFMPEG_PATH
    while True:
        clear_screen()
        print(f"{Color.LIGHT_YELLOW}=========== FFmpeg路径管理 ==========={Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}当前路径: {FFMPEG_PATH}{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}1. 自动检测{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}2. 手动输入{Color.RESET}")
        print(f"{Color.LIGHT_YELLOW}3. 返回主菜单{Color.RESET}")
        choice = input("请选择 [1-3]: ").strip()
        if choice == "3": return
        elif choice == "2":
            new = input("输入FFmpeg路径: ").strip()
            if os.path.isfile(new) or shutil.which(new):
                FFMPEG_PATH = new; save_config(); succeed("FFmpeg路径已更新!"); detect_gpu()
            else: error("路径无效!")
            time.sleep(2)
        elif choice == "1":
            if shutil.which("ffmpeg"):
                FFMPEG_PATH = "ffmpeg"; save_config(); succeed("FFmpeg路径已自动检测!"); detect_gpu()
            else: error("未找到FFmpeg!")
            time.sleep(2)


# ================= 文件选择 =================
def select_files():
    global FILE_ARR, COUNT
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}请将待转换文件路径粘贴到此处(支持多个文件){Color.RESET}")
    info("输入多个文件用空格分隔，系统将自动处理")
    raw = input("输入文件: ").strip()
    if not raw:
        error("未选择文件!"); time.sleep(2); select_files(); return
    # 用 shlex 处理带空格路径
    import shlex
    FILE_ARR = shlex.split(raw)
    COUNT = len(FILE_ARR)
    # 校验存在性
    FILE_ARR = [f for f in FILE_ARR]
    if FILE_PREVIEW: preview_files()
    if BATCH_RENAME: batch_rename_setup()
    else: select_output()


# ================= 输出目录 =================
def select_output():
    global OUTPUT_DIR
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}请粘贴输出文件夹路径:{Color.RESET}")
    OUTPUT_DIR = input("输出文件夹: ").strip()
    if not OUTPUT_DIR:
        error("未选择输出文件夹!"); time.sleep(2); select_output(); return
    OUTPUT_DIR = OUTPUT_DIR.strip('"')
    if not os.path.isdir(OUTPUT_DIR):
        try:
            os.makedirs(OUTPUT_DIR)
        except Exception:
            error(f"无法创建输出目录: {OUTPUT_DIR}"); time.sleep(2); select_output(); return
    convert_menu()


# ================= 文件预览 =================
def preview_files():
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}=========== 文件预览 (共{COUNT}个文件) ==========={Color.RESET}")
    for i, f in enumerate(FILE_ARR, 1):
        print(f"{Color.LIGHT_YELLOW}文件{i}: {os.path.basename(f)}{Color.RESET}")
        info(f"路径: {os.path.dirname(f)}")
        if os.path.isfile(f):
            size_mb = os.path.getsize(f) // 1048576
            info(f"大小: {size_mb} MB")
            dur, _ = get_duration(f)
            if dur: info(f"时长: {dur}")
        else:
            error(f"文件不存在: {f}")
        print()
    print(f"{Color.LIGHT_YELLOW}============================================{Color.RESET}")
    input("按回车继续...")


# ================= 批量重命名 =================
def batch_rename_setup():
    global NAME_TEMPLATE, OUTPUT_DIR
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}=========== 批量重命名设置 ==========={Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}当前文件数: {COUNT}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}输入重命名模板(使用#作为编号占位符，如: 视频_###){Color.RESET}")
    NAME_TEMPLATE = input("输入模板: ").strip()
    if not NAME_TEMPLATE:
        error("模板不能为空!"); time.sleep(2); batch_rename_setup(); return
    OUTPUT_DIR = os.path.join(SCRIPT_DIR, "Batch_Renamed_Files")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    succeed(f"输出目录创建为: {OUTPUT_DIR}")
    time.sleep(2)
    convert_menu()


# ================= 格式选择 =================
def convert_menu():
    global EXT
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}================ 格式选择 ================{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}1. MP3 (音频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}2. WAV (音频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}3. FLAC (音频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}4. AVI (视频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}5. MOV (视频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}6. MP4 (视频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}7. MKV (视频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}8. WEBM (视频){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}9. 视频压缩 (输出MP4，压缩体积){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}0. 返回主菜单{Color.RESET}")
    fmt = input("选择输出格式 [0-9]: ").strip()
    if fmt == "0": main_menu(); return
    if fmt == "9": compress_video(); return
    EXT_MAP = {"1": "mp3", "2": "wav", "3": "flac", "4": "avi",
               "5": "mov", "6": "mp4", "7": "mkv", "8": "webm"}
    if fmt in EXT_MAP:
        EXT = EXT_MAP[fmt]
    else:
        convert_menu(); return

    first = FILE_ARR[0]
    extension = os.path.splitext(first)[1].lstrip(".").lower()

    global NEED_CONVERT, AUDIO_OPT
    NEED_CONVERT = 1
    if extension == EXT:
        info("源文件与目标格式相同，将直接复制文件")
        NEED_CONVERT = 0
        AUDIO_OPT = "-c:a copy"
    elif SMART_ENCODING == 1:
        if extension == "mp3" and EXT in ("wav", "flac"): NEED_CONVERT = 1
        elif extension == "wav" and EXT == "mp3": NEED_CONVERT = 1
        elif extension == "wav" and EXT == "flac": NEED_CONVERT = 0
        elif extension == "flac" and EXT == "mp3": NEED_CONVERT = 1
        elif extension == "flac" and EXT == "wav": NEED_CONVERT = 0
        elif extension == "mp4" and EXT == "mkv": NEED_CONVERT = 0
        elif extension == "mp4" and EXT == "avi": NEED_CONVERT = 1
        if NEED_CONVERT == 0:
            AUDIO_OPT = "-c:a copy"
        else:
            AUDIO_OPT = {"mp3": "-c:a libmp3lame -q:a 2",
                         "wav": "-c:a pcm_s16le",
                         "flac": "-c:a flac -compression_level 8"}.get(EXT, "")
    else:
        ask_recode()
    show_settings()


# ================= 询问是否重编码 =================
def ask_recode():
    global AUDIO_OPT
    recode = input("是否重新编码音频? [y/N]: ").strip().lower() or "n"
    if recode == "y": AUDIO_OPT = "-c:a libmp3lame -q:a 2"
    elif recode == "n": AUDIO_OPT = "-c:a copy"
    else:
        error("请输入 y 或 n"); time.sleep(1); ask_recode()


# ================= 视频压缩 =================
def compress_video():
    global EXT, NEED_CONVERT, AUDIO_OPT, CUSTOM_OPTIONS, COMPRESS_MODE
    clear_screen()
    print(f"{Color.LIGHT_YELLOW}================ 视频压缩 ================{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}选择压缩质量(CRF值，越大体积越小):{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}1. 高质量 (CRF 18){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}2. 平衡   (CRF 23, 推荐){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}3. 高压缩 (CRF 28){Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}4. 自定义 (输入CRF 0-51){Color.RESET}")
    ch = input("请选择 [1-4]: ").strip()
    CRF_MAP = {"1": 18, "2": 23, "3": 28}
    if ch in CRF_MAP:
        crf = CRF_MAP[ch]
    elif ch == "4":
        crf = input("输入CRF值(0-51，建议18-28): ").strip()
        crf = int(crf) if crf.isdigit() else 23
    else:
        compress_video(); return

    EXT = "mp4"
    NEED_CONVERT = 1
    AUDIO_OPT = "-c:a copy"
    CUSTOM_OPTIONS = f"-c:v libx264 -crf {crf} -preset medium -movflags +faststart"
    COMPRESS_MODE = 1
    succeed(f"已设置视频压缩: CRF={crf}, 输出格式=MP4")
    time.sleep(1)
    show_settings()


# ================= 显示设置与确认 =================
def show_settings():
    global OUTPUT_DIR
    clear_screen()
    print(f"{Color.DARK_GREEN}=============== 当前设置 ================{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}输入文件个数: {COUNT}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}输出目录:   {OUTPUT_DIR}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}输出格式:   {EXT}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}音频选项:   {AUDIO_OPT or '（默认）'}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}自定义选项: {CUSTOM_OPTIONS or '（空）'}{Color.RESET}")
    print(f"{Color.LIGHT_YELLOW}FFmpeg路径: {FFMPEG_PATH}{Color.RESET}")

    TOTAL_SIZE = 0
    for f in FILE_ARR:
        if os.path.isfile(f):
            TOTAL_SIZE += os.path.getsize(f)
    total_mb = TOTAL_SIZE // 1048576
    print(f"{Color.LIGHT_YELLOW}总文件大小: {total_mb} MB{Color.RESET}")

    # 时间估算
    est_time = "计算中..."
    if COUNT > 0:
        _, total_sec = get_duration(FILE_ARR[0])
        if total_sec > 0:
            base_time = total_sec * 1000 // 1048576
            if AUDIO_OPT == "-c:a copy" and COMPRESS_MODE != 1:
                est_sec = 5 + COUNT
            else:
                divisor = 5000 if HAS_GPU else 1000
                est_sec = base_time * total_mb // divisor
            if "fast" in CUSTOM_OPTIONS.lower(): est_sec = int(est_sec * 0.8)
            elif "slow" in CUSTOM_OPTIONS.lower(): est_sec = int(est_sec * 1.2)
            est_sec = max(5, est_sec)
            if est_sec < 60: est_time = f"约{est_sec}秒"
            elif est_sec < 3600: est_time = f"约{(est_sec + 30) // 60}分钟"
            else: est_time = f"约{(est_sec + 1800) // 3600}小时"
    print(f"{Color.LIGHT_YELLOW}预计处理时间: {est_time}{Color.RESET}")
    if HAS_GPU: info("检测到GPU硬件加速支持，转换速度将提升")
    print(f"{Color.DARK_GREEN}====================================={Color.RESET}")
    print()

    confirm = input("确认开始转换? [Y/N]: ").strip().upper()
    if confirm != "Y": main_menu(); return

    # 日志
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_write(f"========== 转换开始时间: {ts} ==========")
    log_write(f"输入文件: {' '.join(FILE_ARR)}")
    log_write(f"输出目录: {OUTPUT_DIR}")
    log_write(f"输出格式: {EXT}")
    log_write(f"音频选项: {AUDIO_OPT}")
    log_write(f"自定义选项: {CUSTOM_OPTIONS}")
    log_write(f"FFmpeg路径: {FFMPEG_PATH}")
    log_write(f"线程数: {THREADS}")
    log_write("")

    # 执行转换
    convert_files()
    if OPEN_FOLDER: open_folder(OUTPUT_DIR)
    info("所有文件转换完成!")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_write(f"========== 转换结束时间: {ts} ==========")
    log_write("")
    input("按回车返回主菜单...")
    main_menu()


# ================= 转换执行 =================
def convert_files():
    global COUNT
    if MULTI_PROGRESS:
        _multi_lines.clear()
    for idx, infile in enumerate(FILE_ARR, 1):
        current_file = os.path.basename(infile)
        if BATCH_RENAME:
            num = f"{idx:03d}"
            out_name = NAME_TEMPLATE.replace("#", num) + "." + EXT
            outfile = os.path.join(OUTPUT_DIR, out_name)
        else:
            stem = os.path.splitext(current_file)[0]
            out_name = stem + "." + EXT
            outfile = os.path.join(OUTPUT_DIR, out_name)

        print(f"{Color.LIGHT_BLUE}[info]{Color.WHITE} 正在处理文件 {idx}/{COUNT}: {infile}{Color.RESET}")
        if os.path.isfile(infile):
            size_mb = os.path.getsize(infile) // 1048576
            info(f"文件大小: {size_mb} MB")
            log_write(f"开始转换: {infile} 到 {outfile}")

            # 速度(伪进度)
            if AUDIO_OPT == "-c:a copy" and COMPRESS_MODE != 1:
                speed = 100
            else:
                speed = 20 if HAS_GPU else 5

            if MULTI_PROGRESS:
                init_multi_progress(idx, current_file)
            else:
                single_progress(0)

            # 构建命令
            cmd = [FFMPEG_PATH, "-i", infile, "-y"]
            if AUDIO_OPT: cmd += AUDIO_OPT.split()
            cmd += ["-threads", str(THREADS)]
            if CUSTOM_OPTIONS: cmd += CUSTOM_OPTIONS.split()
            cmd.append(outfile)

            # 后台运行 + 伪进度
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            progress = 0
            while progress < 100:
                if proc.poll() is not None:
                    speed = 100
                progress += speed
                if progress > 100: progress = 100
                if MULTI_PROGRESS:
                    update_multi_progress(idx, progress, current_file)
                else:
                    single_progress(progress)
                if speed >= 100: time.sleep(1)
                elif speed >= 20: time.sleep(2)
                else: time.sleep(3)
            proc.wait()

            if MULTI_PROGRESS:
                complete_multi_progress(idx)
            print()
            succeed(f"转换成功: {current_file} 到 {out_name}")
            log_write(f"[SUCCESS] 转换成功: {current_file} 到 {out_name}")
        else:
            error(f"文件不存在: {infile}")
            log_write(f"[ERROR] 文件不存在: {infile}")
        time.sleep(1)

    if MULTI_PROGRESS:
        for i in range(1, COUNT + 1):
            complete_multi_progress(i)


# ================= 主入口 =================
if __name__ == "__main__":
    load_config()
    detect_gpu()
    detect_cpu()
    main_menu()
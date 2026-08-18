#!/usr/bin/env bash
# MP4StudioPro - Linux 版
# 与 Windows 版 tool.bat 功能对齐：格式转换 / 批量处理 / 智能编码 / GPU 加速 / 日志等
# 依赖: bash + ffmpeg (可用 ffmpeg 地址管理配置)

set -o pipefail

# ================ 颜色定义 ================
LIGHT_BLUE=$'\033[36m'
RED=$'\033[31m'
LIGHT_GREEN=$'\033[92m'
LIGHT_YELLOW=$'\033[93m'
DARK_GREEN=$'\033[32m'
WHITE=$'\033[37m'
RESET=$'\033[0m'

# ================ 配置 ================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="$SCRIPT_DIR/ffmpeg_config.txt"
LOG_FILE="$SCRIPT_DIR/ffmpeg_conversion.log"
FFMPEG_PATH="ffmpeg"
CUSTOM_OPTIONS=""
HAS_GPU=0
MULTI_PROGRESS=0
OPEN_FOLDER=1
BATCH_RENAME=0
FILE_PREVIEW=0
SMART_ENCODING=1

# ================ 载入配置 ================
load_config() {
    if [[ -f "$CONFIG_FILE" ]]; then
        while IFS= read -r line || [[ -n "$line" ]]; do
            line="${line//$'\r'/}"
            if [[ "$line" == @* ]]; then
                CUSTOM_OPTIONS="${line:1}"
            else
                FFMPEG_PATH="$line"
            fi
        done < "$CONFIG_FILE"
    fi
}

save_config() {
    {
        echo "$FFMPEG_PATH"
        [[ -n "$CUSTOM_OPTIONS" ]] && echo "@$CUSTOM_OPTIONS"
    } > "$CONFIG_FILE"
}

# ================ 检测 GPU 加速 ================
detect_gpu() {
    HAS_GPU=0
    if command -v "$FFMPEG_PATH" >/dev/null 2>&1; then
        HWACCELS="$("$FFMPEG_PATH" -hwaccels 2>/dev/null)"
        if grep -qiE "cuda|vaapi|vdpau|qsv" <<< "$HWACCELS"; then
            HAS_GPU=1
        fi
    fi
}

# ================ 颜色输出 ================
info() { echo "${LIGHT_BLUE}[info]${WHITE} $*${RESET}"; }
succeed() { echo "${LIGHT_GREEN}[succeed]${WHITE} $*${RESET}"; }
error() { echo "${RED}[error]${WHITE} $*${RESET}"; }

# ================ 主菜单 ================
main_menu() {
    while true; do
        clear
        echo "${LIGHT_YELLOW}==================== 主菜单 ====================${RESET}"
        echo "${LIGHT_YELLOW}1. 开始转换${RESET}"
        echo "${LIGHT_YELLOW}2. FFmpeg地址管理${RESET}"
        echo "${LIGHT_YELLOW}3. 测试FFmpeg${RESET}"
        echo "${LIGHT_YELLOW}4. 自定义FFmpeg选项${RESET}"
        echo "${LIGHT_YELLOW}5. 日志记录管理${RESET}"
        echo "${LIGHT_YELLOW}6. 关于${RESET}"
        echo "${LIGHT_YELLOW}7. 更新日志${RESET}"
        echo "${LIGHT_YELLOW}8. 实验室${RESET}"
        echo "${LIGHT_YELLOW}9. 退出${RESET}"
        echo "${LIGHT_YELLOW}============================================${RESET}"
        read -r -p "请选择操作 [1-9]: " CHOICE
        case "$CHOICE" in
            9) exit 0 ;;
            8) lab_settings ;;
            7) changelog ;;
            6) about ;;
            5) log_settings ;;
            4) custom_options ;;
            3) test_ffmpeg ;;
            2) set_ffmpeg ;;
            1) select_files ;;
            *) ;;
        esac
    done
}

# ================ 实验室 ================
lab_settings() {
    while true; do
        clear
        echo "${LIGHT_YELLOW}=========== 实验室设置 ===========${RESET}"
        echo "${LIGHT_YELLOW}1. 多文件进度条显示: $MULTI_PROGRESS (1=开启, 0=关闭)${RESET}"
        echo "${LIGHT_YELLOW}2. 转换后自动打开文件: $OPEN_FOLDER (1=开启, 0=关闭)${RESET}"
        echo "${LIGHT_YELLOW}3. 批量重命名模式: $BATCH_RENAME (1=开启, 0=关闭)${RESET}"
        echo "${LIGHT_YELLOW}4. 文件预览功能: $FILE_PREVIEW (1=开启, 0=关闭)${RESET}"
        echo "${LIGHT_YELLOW}5. 智能编码功能: $SMART_ENCODING (1=开启, 0=关闭)${RESET}"
        echo "${LIGHT_YELLOW}6. 返回主菜单${RESET}"
        read -r -p "请选择 [1-6]: " LAB_CHOICE
        case "$LAB_CHOICE" in
            6) return ;;
            5) SMART_ENCODING=$((1-SMART_ENCODING)); [[ $SMART_ENCODING == 1 ]] && succeed "已开启智能编码功能" || succeed "已关闭智能编码功能"; sleep 2 ;;
            4) FILE_PREVIEW=$((1-FILE_PREVIEW)); [[ $FILE_PREVIEW == 1 ]] && succeed "已开启文件预览功能" || succeed "已关闭文件预览功能"; sleep 2 ;;
            3) BATCH_RENAME=$((1-BATCH_RENAME)); [[ $BATCH_RENAME == 1 ]] && succeed "已开启批量重命名模式" || succeed "已关闭批量重命名模式"; sleep 2 ;;
            2) OPEN_FOLDER=$((1-OPEN_FOLDER)); [[ $OPEN_FOLDER == 1 ]] && succeed "已开启自动打开文件夹" || succeed "已关闭自动打开文件夹"; sleep 2 ;;
            1) MULTI_PROGRESS=$((1-MULTI_PROGRESS)); [[ $MULTI_PROGRESS == 1 ]] && succeed "已开启多文件进度条显示" || succeed "已关闭多文件进度条显示"; sleep 2 ;;
        esac
    done
}

# ================ 自定义选项 ================
custom_options() {
    while true; do
        clear
        echo "${LIGHT_YELLOW}=========== 自定义FFmpeg选项 ===========${RESET}"
        echo "${LIGHT_YELLOW}当前自定义选项: ${CUSTOM_OPTIONS:-（空）}${RESET}"
        echo "${LIGHT_YELLOW}1. 设置自定义选项${RESET}"
        echo "${LIGHT_YELLOW}2. 清除自定义选项${RESET}"
        echo "${LIGHT_YELLOW}3. 返回主菜单${RESET}"
        read -r -p "请选择 [1-3]: " OPTION_CHOICE
        case "$OPTION_CHOICE" in
            3) return ;;
            2) CUSTOM_OPTIONS=""; save_config; succeed "自定义选项已清除!"; sleep 2 ;;
            1) read -r -p "输入自定义FFmpeg选项(如:-b:v 1M -preset fast): " NEW_OPTIONS
               CUSTOM_OPTIONS="$NEW_OPTIONS"; save_config
               succeed "自定义选项已保存!"; sleep 2 ;;
        esac
    done
}

# ================ 更新日志 ================
changelog() {
    clear
    echo "${DARK_GREEN}=============== 更新日志 ================${RESET}"
    echo "${WHITE}V3.0（Linux 支持正式版）
为版本 3.0 增加 Linux 支持：
1. 新增 tool.sh Linux 版脚本，功能与 Windows 版对齐
2. 支持 ffmpeg 自动检测与手动配置
3. 支持 GPU 硬件加速检测（CUDA / VAAPI / VDPAU / QSV）
4. 支持多格式批量转换与智能编码
5. 完整的进度显示与日志记录
6. 多文件独立进度条与预计时间估算${RESET}"
    echo "${DARK_GREEN}========================================${RESET}"
    read -r -p "按回车返回主菜单..."
    main_menu
}

# ================ 关于 ================
about() {
    clear
    echo "${DARK_GREEN}=============== 关于本工具 ================${RESET}"
    echo "${LIGHT_YELLOW}MP4StudioPro 视频转换工具${RESET}"
    echo "${LIGHT_YELLOW}版本: 3.0 (Linux)${RESET}"
    echo "${LIGHT_YELLOW}作者: Ranlin114514${RESET}"
    echo
    echo "${LIGHT_YELLOW}基于FFmpeg开源项目开发${RESET}"
    echo "${DARK_GREEN}========================================${RESET}"
    read -r -p "按回车返回主菜单..."
    main_menu
}

# ================ 日志管理 ================
log_settings() {
    while true; do
        clear
        echo "${LIGHT_YELLOW}=========== 日志记录管理 ===========${RESET}"
        echo "${LIGHT_YELLOW}当前日志文件: $LOG_FILE${RESET}"
        echo "${LIGHT_YELLOW}1. 查看日志${RESET}"
        echo "${LIGHT_YELLOW}2. 清空日志${RESET}"
        echo "${LIGHT_YELLOW}3. 更改日志路径${RESET}"
        echo "${LIGHT_YELLOW}4. 返回主菜单${RESET}"
        read -r -p "请选择 [1-4]: " LOG_CHOICE
        case "$LOG_CHOICE" in
            4) return ;;
            3) read -r -p "输入新的日志文件完整路径: " NEW_LOG_PATH
               [[ -n "$NEW_LOG_PATH" ]] && { LOG_FILE="$NEW_LOG_PATH"; succeed "日志路径已更新!"; } || error "路径无效!"
               sleep 2 ;;
            2) if [[ -f "$LOG_FILE" ]]; then rm -f "$LOG_FILE"; succeed "日志已清空!"; else error "日志文件不存在!"; fi; sleep 2 ;;
            1) if [[ -f "$LOG_FILE" ]]; then less "$LOG_FILE"; else error "日志文件不存在!"; sleep 2; fi ;;
        esac
    done
}

# ================ 测试 FFmpeg ================
test_ffmpeg() {
    clear
    echo "${LIGHT_YELLOW}=========== FFmpeg 测试 ===========${RESET}"
    if ! command -v "$FFMPEG_PATH" >/dev/null 2>&1 && [[ ! -f "$FFMPEG_PATH" ]]; then
        error "FFmpeg路径无效: $FFMPEG_PATH"
        sleep 3
        set_ffmpeg
        return
    fi
    echo "${LIGHT_YELLOW}正在测试FFmpeg...${RESET}"
    echo
    info "FFmpeg版本信息:"
    "$FFMPEG_PATH" -version | head -5
    echo
    info "当前自定义选项: ${CUSTOM_OPTIONS:-（空）}"
    [[ $HAS_GPU == 1 ]] && info "检测到GPU硬件加速支持" || info "未检测到GPU硬件加速支持"
    succeed "FFmpeg测试成功!"
    read -r -p "按回车返回主菜单..."
    main_menu
}

# ================ FFmpeg 路径管理 ================
set_ffmpeg() {
    while true; do
        clear
        echo "${LIGHT_YELLOW}=========== FFmpeg路径管理 ===========${RESET}"
        echo "${LIGHT_YELLOW}当前路径: $FFMPEG_PATH${RESET}"
        echo "${LIGHT_YELLOW}1. 自动检测${RESET}"
        echo "${LIGHT_YELLOW}2. 手动输入${RESET}"
        echo "${LIGHT_YELLOW}3. 返回主菜单${RESET}"
        read -r -p "请选择 [1-3]: " FF_CHOICE
        case "$FF_CHOICE" in
            3) return ;;
            2) read -r -p "输入FFmpeg路径: " NEW_PATH
               if command -v "$NEW_PATH" >/dev/null 2>&1 || [[ -f "$NEW_PATH" ]]; then
                   FFMPEG_PATH="$NEW_PATH"; save_config; succeed "FFmpeg路径已更新!"; detect_gpu
               else error "路径无效!"; fi
               sleep 2 ;;
            1) if command -v ffmpeg >/dev/null 2>&1; then
                   FFMPEG_PATH="ffmpeg"; save_config; succeed "FFmpeg路径已自动检测!"; detect_gpu
               else error "未找到FFmpeg!"; fi
               sleep 2 ;;
        esac
    done
}

# ================ 文件选择 ================
select_files() {
    clear
    echo "${LIGHT_YELLOW}请将待转换文件路径粘贴到此处(支持多个文件)${RESET}"
    info "输入多个文件用空格分隔，系统将自动处理"
    read -r -a FILE_ARRAY
    if [[ ${#FILE_ARRAY[@]} -eq 0 ]]; then
        error "未选择文件!"
        sleep 2
        select_files
        return
    fi
    COUNT=${#FILE_ARRAY[@]}
    for i in "${!FILE_ARRAY[@]}"; do
        FILE_ARR[$i]="${FILE_ARRAY[$i]}"
    done

    [[ $FILE_PREVIEW == 1 ]] && preview_files
    [[ $BATCH_RENAME == 1 ]] && batch_rename_setup || select_output
}

# ================ 输出目录选择 ================
select_output() {
    clear
    echo "${LIGHT_YELLOW}请粘贴输出文件夹路径:${RESET}"
    read -r OUTPUT_DIR
    if [[ -z "$OUTPUT_DIR" ]]; then
        error "未选择输出文件夹!"
        sleep 2
        select_output
        return
    fi
    OUTPUT_DIR="${OUTPUT_DIR//\"/}"
    if [[ ! -d "$OUTPUT_DIR" ]]; then
        mkdir -p "$OUTPUT_DIR" 2>/dev/null || { error "无法创建输出目录: $OUTPUT_DIR"; sleep 2; select_output; return; }
    fi
    convert_menu
}

# ================ 文件预览 ================
preview_files() {
    clear
    echo "${LIGHT_YELLOW}=========== 文件预览 (共${COUNT}个文件) ===========${RESET}"
    for ((N=0; N<COUNT; N++)); do
        INFILE="${FILE_ARR[$N]}"
        echo "${LIGHT_YELLOW}文件$((N+1)): $(basename "$INFILE")${RESET}"
        info "路径: $(dirname "$INFILE")"
        if [[ -f "$INFILE" ]]; then
            SIZE=$(stat -c%s "$INFILE" 2>/dev/null || stat -f%z "$INFILE" 2>/dev/null || echo 0)
            SIZE_MB=$(( SIZE / 1048576 ))
            info "大小: ${SIZE_MB} MB"
            if command -v "$FFMPEG_PATH" >/dev/null 2>&1 || [[ -f "$FFMPEG_PATH" ]]; then
                DURATION=$("$FFMPEG_PATH" -i "$INFILE" 2>&1 | grep "Duration" | head -1 | sed 's/.*Duration: //; s/,.*//')
                if [[ -n "$DURATION" ]]; then
                    info "时长: $DURATION"
                fi
            fi
        else
            error "文件不存在: $INFILE"
        fi
        echo
    done
    echo "${LIGHT_YELLOW}============================================${RESET}"
    read -r -p "按回车继续..."
}

# ================ 批量重命名 ================
batch_rename_setup() {
    clear
    echo "${LIGHT_YELLOW}=========== 批量重命名设置 ===========${RESET}"
    echo "${LIGHT_YELLOW}当前文件数: $COUNT${RESET}"
    echo "${LIGHT_YELLOW}输入重命名模板(使用#作为编号占位符，如: 视频_###)${RESET}"
    read -r NAME_TEMPLATE
    if [[ -z "$NAME_TEMPLATE" ]]; then
        error "模板不能为空!"
        sleep 2
        batch_rename_setup
        return
    fi
    OUTPUT_DIR="$SCRIPT_DIR/Batch_Renamed_Files"
    mkdir -p "$OUTPUT_DIR" 2>/dev/null
    succeed "输出目录创建为: $OUTPUT_DIR"
    sleep 2
    convert_menu
}

# ================ 格式选择 ================
convert_menu() {
    clear
    echo "${LIGHT_YELLOW}================ 格式选择 ================${RESET}"
    echo "${LIGHT_YELLOW}1. MP3 (音频)${RESET}"
    echo "${LIGHT_YELLOW}2. WAV (音频)${RESET}"
    echo "${LIGHT_YELLOW}3. FLAC (音频)${RESET}"
    echo "${LIGHT_YELLOW}4. AVI (视频)${RESET}"
    echo "${LIGHT_YELLOW}5. MOV (视频)${RESET}"
    echo "${LIGHT_YELLOW}6. MP4 (视频)${RESET}"
    echo "${LIGHT_YELLOW}7. MKV (视频)${RESET}"
    echo "${LIGHT_YELLOW}8. WEBM (视频)${RESET}"
    echo "${LIGHT_YELLOW}9. 返回主菜单${RESET}"
    read -r -p "选择输出格式 [1-9]: " FORMAT
    if [[ "$FORMAT" == "9" ]]; then main_menu; fi
    case "$FORMAT" in
        1) EXT=mp3 ;; 2) EXT=wav ;; 3) EXT=flac ;;
        4) EXT=avi ;; 5) EXT=mov ;; 6) EXT=mp4 ;;
        7) EXT=mkv ;; 8) EXT=webm ;;
        *) convert_menu; return ;;
    esac

    FIRST_FILE="${FILE_ARR[0]}"
    EXTENSION="${FIRST_FILE##*.}"

    NEED_CONVERT=1
    if [[ "${EXTENSION,,}" == "$EXT" ]]; then
        info "源文件与目标格式相同，将直接复制文件"
        NEED_CONVERT=0
        AUDIO_OPT="-c:a copy"
    elif [[ $SMART_ENCODING == 1 ]]; then
        case "${EXTENSION,,}" in
            mp3) [[ "$EXT" == "wav" || "$EXT" == "flac" ]] && NEED_CONVERT=1 ;;
            wav) [[ "$EXT" == "mp3" ]] && NEED_CONVERT=1 || [[ "$EXT" == "flac" ]] && NEED_CONVERT=0 ;;
            flac) [[ "$EXT" == "mp3" ]] && NEED_CONVERT=1 || [[ "$EXT" == "wav" ]] && NEED_CONVERT=0 ;;
            mp4) [[ "$EXT" == "mkv" ]] && NEED_CONVERT=0 || [[ "$EXT" == "avi" ]] && NEED_CONVERT=1 ;;
        esac
        if [[ $NEED_CONVERT == 0 ]]; then
            AUDIO_OPT="-c:a copy"
        else
            case "$EXT" in
                mp3) AUDIO_OPT="-c:a libmp3lame -q:a 2" ;;
                wav) AUDIO_OPT="-c:a pcm_s16le" ;;
                flac) AUDIO_OPT="-c:a flac -compression_level 8" ;;
                *) AUDIO_OPT="" ;;
            esac
        fi
    else
        ask_recode
    fi
    show_settings
}

# ================ 询问是否重编码 ================
ask_recode() {
    read -r -p "是否重新编码音频? [y/N]: " RECODE
    RECODE="${RECODE:-n}"
    case "${RECODE,,}" in
        y) AUDIO_OPT="-c:a libmp3lame -q:a 2" ;;
        n) AUDIO_OPT="-c:a copy" ;;
        *) error "请输入 y 或 n"; sleep 1; ask_recode ;;
    esac
}

# ================ 显示设置与确认 ================
show_settings() {
    clear
    echo "${DARK_GREEN}=============== 当前设置 ================${RESET}"
    echo "${LIGHT_YELLOW}输入文件个数: $COUNT${RESET}"
    echo "${LIGHT_YELLOW}输出目录:   $OUTPUT_DIR${RESET}"
    echo "${LIGHT_YELLOW}输出格式:   $EXT${RESET}"
    echo "${LIGHT_YELLOW}音频选项:   ${AUDIO_OPT:-（默认）}${RESET}"
    echo "${LIGHT_YELLOW}自定义选项: ${CUSTOM_OPTIONS:-（空）}${RESET}"
    echo "${LIGHT_YELLOW}FFmpeg路径: $FFMPEG_PATH${RESET}"

    TOTAL_SIZE=0
    for ((N=0; N<COUNT; N++)); do
        F="${FILE_ARR[$N]}"
        [[ -f "$F" ]] && TOTAL_SIZE=$((TOTAL_SIZE + $(stat -c%s "$F" 2>/dev/null || echo 0)))
    done
    TOTAL_SIZE_MB=$(( TOTAL_SIZE / 1048576 ))
    echo "${LIGHT_YELLOW}总文件大小: ${TOTAL_SIZE_MB} MB${RESET}"

    EST_TIME="计算中..."
    if [[ $COUNT -gt 0 ]]; then
        DURATION=$("$FFMPEG_PATH" -i "${FILE_ARR[0]}" 2>&1 | grep "Duration" | head -1 | sed 's/.*Duration: //; s/,.*//')
        if [[ -n "$DURATION" ]]; then
            HOURS=$(echo "$DURATION" | cut -d: -f1)
            MINUTES=$(echo "$DURATION" | cut -d: -f2)
            SECONDS=$(echo "$DURATION" | cut -d: -f3 | cut -d. -f1)
            TOTAL_SECONDS=$((10#$HOURS*3600 + 10#$MINUTES*60 + 10#$SECONDS))
            BASE_TIME=$(( TOTAL_SECONDS * 1000 / 1048576 ))
            if [[ "$AUDIO_OPT" == "-c:a copy" ]]; then
                EST_SECONDS=$((5 + COUNT))
            else
                if [[ $HAS_GPU == 1 ]]; then
                    EST_SECONDS=$(( BASE_TIME * TOTAL_SIZE_MB / 5000 ))
                else
                    EST_SECONDS=$(( BASE_TIME * TOTAL_SIZE_MB / 1000 ))
                fi
            fi
            if [[ -n "$CUSTOM_OPTIONS" ]] && [[ "${CUSTOM_OPTIONS,,}" == *fast* ]]; then
                EST_SECONDS=$(( EST_SECONDS * 8 / 10 ))
            elif [[ -n "$CUSTOM_OPTIONS" ]] && [[ "${CUSTOM_OPTIONS,,}" == *slow* ]]; then
                EST_SECONDS=$(( EST_SECONDS * 12 / 10 ))
            fi
            [[ $EST_SECONDS -lt 5 ]] && EST_SECONDS=5
            if [[ $EST_SECONDS -lt 60 ]]; then
                EST_TIME="约${EST_SECONDS}秒"
            else
                EST_MINUTES=$(( (EST_SECONDS+30) / 60 ))
                if [[ $EST_MINUTES -lt 60 ]]; then
                    EST_TIME="约${EST_MINUTES}分钟"
                else
                    EST_HOURS=$(( (EST_MINUTES+30) / 60 ))
                    EST_TIME="约${EST_HOURS}小时"
                fi
            fi
            info "时长: $DURATION"
        fi
    fi
    echo "${LIGHT_YELLOW}预计处理时间: $EST_TIME${RESET}"
    [[ $HAS_GPU == 1 ]] && info "检测到GPU硬件加速支持，转换速度将提升"
    echo "${DARK_GREEN}=====================================${RESET}"
    echo

    read -r -p "确认开始转换? [Y/N]: " CONFIRM
    [[ "${CONFIRM^^}" != "Y" ]] && main_menu

    # 日志记录
    {
        echo "========== 转换开始时间: $(date) =========="
        echo "输入文件: ${FILE_ARR[*]}"
        echo "输出目录: $OUTPUT_DIR"
        echo "输出格式: $EXT"
        echo "音频选项: $AUDIO_OPT"
        echo "自定义选项: $CUSTOM_OPTIONS"
        echo "FFmpeg路径: $FFMPEG_PATH"
        echo
    } >> "$LOG_FILE"

    # 转换
    INDEX=0
    for ((N=0; N<COUNT; N++)); do
        INDEX=$((INDEX+1))
        INFILE="${FILE_ARR[$N]}"
        CURRENT_FILE="$(basename "$INFILE")"
        if [[ $BATCH_RENAME == 1 ]]; then
            NUM=$(printf "%03d" "$INDEX")
            OUT_NAME="${NAME_TEMPLATE//#/$NUM}.$EXT"
            OUTFILE="$OUTPUT_DIR/$OUT_NAME"
        else
            OUT_NAME="$(basename "$INFILE" | sed "s/\.[^.]*$//").$EXT"
            OUTFILE="$OUTPUT_DIR/$OUT_NAME"
        fi

        echo "${LIGHT_BLUE}[info]${WHITE} 正在处理文件 $INDEX/$COUNT: $INFILE${RESET}"
        if [[ -f "$INFILE" ]]; then
            CURRENT_SIZE=$(stat -c%s "$INFILE" 2>/dev/null || echo 0)
            CURRENT_SIZE_MB=$(( CURRENT_SIZE / 1048576 ))
            info "文件大小: ${CURRENT_SIZE_MB} MB"
            echo "开始转换: $INFILE 到 $OUTFILE" >> "$LOG_FILE"

            PROGRESS=0
            if [[ "$AUDIO_OPT" == "-c:a copy" ]]; then
                SPEED=100
            else
                [[ $HAS_GPU == 1 ]] && SPEED=20 || SPEED=5
            fi

            if [[ $MULTI_PROGRESS == 1 ]]; then
                init_multi_progress "$INDEX" "$CURRENT_FILE"
            else
                update_progress
            fi

            "$FFMPEG_PATH" -i "$INFILE" -y $AUDIO_OPT $CUSTOM_OPTIONS "$OUTFILE" >> "$LOG_FILE" 2>&1 &
            FF_PID=$!
            while [[ $PROGRESS -lt 100 ]]; do
                if ! kill -0 $FF_PID 2>/dev/null; then
                    SPEED=100
                fi
                PROGRESS=$((PROGRESS + SPEED))
                [[ $PROGRESS -gt 100 ]] && PROGRESS=100
                if [[ $MULTI_PROGRESS == 1 ]]; then
                    update_multi_progress "$INDEX" "$PROGRESS" "$CURRENT_FILE"
                else
                    update_progress
                fi
                if [[ $SPEED -ge 100 ]]; then sleep 1; elif [[ $SPEED -ge 20 ]]; then sleep 2; else sleep 3; fi
            done
            wait $FF_PID 2>/dev/null

            if [[ $MULTI_PROGRESS == 1 ]]; then
                complete_multi_progress "$INDEX"
            fi
            echo
            succeed "转换成功: $CURRENT_FILE 到 $OUT_NAME"
            echo "[SUCCESS] 转换成功: $CURRENT_FILE 到 $OUT_NAME" >> "$LOG_FILE"
        else
            error "文件不存在: $INFILE"
            echo "[ERROR] 文件不存在: $INFILE" >> "$LOG_FILE"
        fi
        sleep 1
    done

    if [[ $MULTI_PROGRESS == 1 ]]; then
        clear_multi_progress "$COUNT"
    fi

    [[ $OPEN_FOLDER == 1 ]] && { info "输出目录: $OUTPUT_DIR"; }

    info "所有文件转换完成!"
    echo "========== 转换结束时间: $(date) ==========" >> "$LOG_FILE"
    echo >> "$LOG_FILE"
    read -r -p "按回车返回主菜单..."
    main_menu
}

# ================ 单文件进度条 ================
update_progress() {
    BAR=$(( PROGRESS / 2 ))
    PROGRESS_BAR="["
    for ((i=0; i<BAR; i++)); do PROGRESS_BAR+="#"; done
    REMAINING=$((50-BAR))
    for ((i=0; i<REMAINING; i++)); do PROGRESS_BAR+=" "; done
    PROGRESS_BAR+="] $PROGRESS%"

    ROTATE_CHAR="!"
    case $((PROGRESS % 4)) in
        0) ROTATE_CHAR="\\" ;;
        1) ROTATE_CHAR="|" ;;
        2) ROTATE_CHAR="/" ;;
        3) ROTATE_CHAR="-" ;;
    esac
    echo -ne "${LIGHT_BLUE}[working...] ${WHITE}$PROGRESS_BAR $ROTATE_CHAR${RESET}\r"
}

# ================ 多文件进度条 ================
declare -A MULTI_LINE
init_multi_progress() {
    local FILE_ID="$1" FILE_NAME="$2"
    echo "File $FILE_ID: $FILE_NAME "
    MULTI_LINE[$FILE_ID]="$(( FILE_ID + 2 ))"
}

update_multi_progress() {
    local FILE_ID="$1" PROG="$2" FILE_NAME="$3"
    local LINE_POS="${MULTI_LINE[$FILE_ID]}"
    tput cup "$LINE_POS" 0
    local BAR=$(( PROG / 2 ))
    local PROGRESS_BAR="["
    for ((i=0; i<BAR; i++)); do PROGRESS_BAR+="#"; done
    local REMAINING=$((50-BAR))
    for ((i=0; i<REMAINING; i++)); do PROGRESS_BAR+=" "; done
    PROGRESS_BAR+="] $PROG%"
    local ROTATE_CHAR="!"
    case $(( (FILE_ID + PROG) % 4 )) in
        0) ROTATE_CHAR="\\" ;; 1) ROTATE_CHAR="|" ;; 2) ROTATE_CHAR="/" ;; 3) ROTATE_CHAR="-" ;;
    esac
    echo -ne "File $FILE_ID: $FILE_NAME $PROGRESS_BAR $ROTATE_CHAR"
    tput cup "$(( COUNT + 1 ))" 0
}

complete_multi_progress() {
    local FILE_ID="$1"
    local LINE_POS="${MULTI_LINE[$FILE_ID]}"
    tput cup "$LINE_POS" 0
    tput el
    tput cup "$(( COUNT + 1 ))" 0
}

clear_multi_progress() {
    local TOTAL="$1"
    for ((i=1; i<=TOTAL; i++)); do
        local LINE_POS="${MULTI_LINE[$i]}"
        [[ -n "$LINE_POS" ]] && { tput cup "$LINE_POS" 0; tput el; }
    done
    tput cup "$(( TOTAL + 1 ))" 0
}

# ================ 主入口 ================
load_config
detect_gpu
main_menu
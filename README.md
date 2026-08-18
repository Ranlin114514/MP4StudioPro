# MP4StudioPro

一个开源的 MP4 格式转换工具，支持 **Windows / Linux** 双平台，调用开源项目 FFmpeg 完成文件格式转换。

An open-source MP4 format conversion tool, supporting **Windows / Linux**, powered by FFmpeg.

![license](https://img.shields.io/badge/license-GPLv3-blue.svg)

## 功能特性 / Features

- 🎯 **多格式转换**：支持 MP4、MKV、AVI、MOV、WEBM 及 MP3、WAV、FLAC 等音频格式
- ⚡ **批量处理**：一次输入多个文件，自动批量转换
- 🧠 **智能编码**：自动检测能否直接复制音轨，无需重编码时免转码提速
- 🖥️ **GPU 加速检测**：Windows 识别 CUDA / DXVA2 / QSV；Linux 识别 CUDA / VAAPI / VDPAU / QSV
- 📊 **实时进度条**：单文件 / 多文件独立进度显示与动画
- ⏱️ **时间估算**：基于文件大小与编码方式预估处理时间
- 🔧 **高度可定制**：自定义 FFmpeg 路径与参数，满足高级需求
- 📝 **完整日志**：自动记录每次转换过程，便于追踪与排错
- 📁 **智能管理**：文件预览、批量重命名、完成后自动打开输出目录

## 使用方法 / Usage

### Windows
1. 下载工具包并解压
2. 双击运行根目录下的 `tool.bat`
3. 在主菜单中选择需要进行的操作所对应的序号

### Linux
1. 下载工具包并解压
2. 打开终端，进入工具目录并赋予可执行权限：
   ```bash
   cd MP4StudioPro
   chmod +x tool.sh
   ```
3. 运行脚本：
   ```bash
   ./tool.sh
   ```
4. 在主菜单中选择需要进行的操作所对应的序号

> 需要本地已安装 FFmpeg（Windows / Linux 均可通过系统包管理器或官网安装），或在主菜单「FFmpeg 地址管理」中设置 FFmpeg 可执行文件路径。Linux 依赖 `bash` 与 `ffmpeg`。

## 依赖 / Dependencies

本项目基于 [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases) 的 FFmpeg 构建，FFmpeg 是一个完整的跨平台音频视频录制、转换与流媒体解决方案。

## 视频教程 / Tutorial

- B 站教程：[点击观看](https://www.bilibili.com/video/BV1PeKGzgEza/?vd_source=2b27d3d7096ee9b8e89ce2f7be8fdf27)

## 下载 / Download

- 国内网盘链接：[https://huanglinran.lanzouu.com/b00wmse57a](https://huanglinran.lanzouu.com/b00wmse57a)
- 提取码：`bibo`

## 版本历史 / Changelog

详见 [更新日志.txt](更新日志.txt)。当前版本：**V3.0（正式版，支持 Windows / Linux）**

## 致谢 / Credits

- [FFmpeg](https://ffmpeg.org)：跨平台音频视频处理解决方案
- [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)：本项目使用的 FFmpeg 构建版本

## 开源协议 / License

[GPL-3.0](LICENSE)
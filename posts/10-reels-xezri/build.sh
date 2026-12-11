#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FFMPEG="${FFMPEG:-$(command -v ffmpeg)}"
export FFPROBE="${FFPROBE:-$(command -v ffprobe)}"
exec "${REEL_PYTHON:-/usr/bin/python3}" render.py

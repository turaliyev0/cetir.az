#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FFMPEG="${FFMPEG:-/opt/homebrew/bin/ffmpeg}"
export FFPROBE="${FFPROBE:-/opt/homebrew/bin/ffprobe}"
exec "${REEL_PYTHON:-/usr/bin/python3}" make.py "$@"

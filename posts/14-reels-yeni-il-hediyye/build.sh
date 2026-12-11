#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FFMPEG="${FFMPEG:-$(command -v ffmpeg)}"
export FFPROBE="${FFPROBE:-$(command -v ffprobe)}"
exec /usr/bin/python3 make.py "$@"

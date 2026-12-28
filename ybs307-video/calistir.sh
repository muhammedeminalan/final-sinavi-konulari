#!/bin/bash
# Kullanim: bash calistir.sh 00_deneme            (edge-tts, olmazsa macOS sesi)
#           bash calistir.sh 00_deneme --ses say  (yalnizca macOS sesi)
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 yok: brew install python"; exit 1; }
if ! command -v ffmpeg >/dev/null; then
  command -v brew >/dev/null || { echo "ffmpeg yok, Homebrew de yok. Once https://brew.sh kurulmali."; exit 1; }
  echo "ffmpeg kuruluyor..."; brew install ffmpeg
fi
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -c "import edge_tts" 2>/dev/null || .venv/bin/pip install -q --upgrade edge-tts || echo "edge-tts kurulamadi, macOS sesi denenecek"
.venv/bin/python uret.py "${1:-00_deneme}" "${@:2}"
if [ "$(uname)" = Darwin ]; then open cikti; fi

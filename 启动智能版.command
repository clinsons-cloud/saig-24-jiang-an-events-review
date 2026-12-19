#!/bin/zsh
set -eu
cd -- "${0:A:h}"
if ! command -v python3 >/dev/null 2>&1; then
  echo '请先安装 Python 3.9 以上版本，或直接用 Chrome 打开江岸行笺.html 离线版。'
  exit 1
fi
echo "江岸行笺 · 24 号智能版。演示时保持这个窗口打开，结束后按 Control+C 停止。"
exec python3 -B serve.py --open

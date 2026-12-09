#!/usr/bin/env bash
# Транскрибирует оба канала звонка ОДНОВРЕМЕННО (не по очереди).
# На песочнице с 2 CPU-ядрами это ~2x быстрее, чем последовательный запуск
# (замер: 3:08 звонок — 2м37с последовательно против 1м16с параллельно).
#
# Использование:
#   tools/transcribe_call_parallel.sh "аудио.mp3" "transcripts/имя_без_расширения"
# Создаст transcripts/имя_без_расширения__left.json и __right.json

set -euo pipefail
AUDIO="$1"
OUT_PREFIX="$2"
MODEL="${3:-small}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/../.." >/dev/null 2>&1 || true

PYTHONPATH="${PYTHONPATH:-/home/user/workspace/.pylibs}" \
  python3 "$SCRIPT_DIR/transcribe_channel.py" "$AUDIO" left "${OUT_PREFIX}__left.json" --model "$MODEL" \
  > "${OUT_PREFIX}__left.log" 2>&1 &
LEFT_PID=$!

PYTHONPATH="${PYTHONPATH:-/home/user/workspace/.pylibs}" \
  python3 "$SCRIPT_DIR/transcribe_channel.py" "$AUDIO" right "${OUT_PREFIX}__right.json" --model "$MODEL" \
  > "${OUT_PREFIX}__right.log" 2>&1 &
RIGHT_PID=$!

wait "$LEFT_PID"
wait "$RIGHT_PID"

echo "DONE both channels: ${OUT_PREFIX}__left.json ${OUT_PREFIX}__right.json"

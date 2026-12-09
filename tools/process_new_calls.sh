#!/usr/bin/env bash
# Главный конвейер: подтянуть новые звонки, распознать оба канала каждого,
# сразу получить диагностику (монологи/удержания) и закоммитить/запушить
# промежуточный результат. Каждый звонок коммитится отдельно — если что-то
# прервётся на середине, предыдущие звонки уже сохранены на GitHub.
#
# Финальную оценку по чек-листу (баллы, критическая ошибка, рекомендация)
# этот скрипт не пишет — это осознанно оставлено на ручной/LLM-разбор,
# потому что требует смыслового сравнения со скриптом разговора, а не
# просто подсчёта пауз и предложений.
#
# Использование:
#   tools/process_new_calls.sh

set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

bash tools/git_sync.sh pull

NEW_FILES=$(bash tools/find_new_calls.sh || true)
if [ -z "$NEW_FILES" ]; then
  echo "Новых звонков без разбора не найдено."
  exit 0
fi

echo "Новые звонки:"
echo "$NEW_FILES"
echo

while IFS= read -r f; do
  [ -z "$f" ] && continue
  base="${f%.mp3}"
  echo "=== $f ==="
  bash tools/transcribe_call_parallel.sh "$f" "transcripts/${base}"

  git add "transcripts/${base}__left.json" "transcripts/${base}__right.json"
  git -c user.name="Audio QA" -c user.email="audio-qa@example.com" \
    commit -m "Транскрипт: $f" >/dev/null
  bash tools/git_sync.sh push

  echo "--- диагностика (черновик для разбора) ---"
  PYTHONPATH="${PYTHONPATH:-/home/user/workspace/.pylibs}" \
    python3 tools/analyze_channels.py \
      "transcripts/${base}__left.json" "transcripts/${base}__right.json"
  echo
done <<< "$NEW_FILES"

echo "Готово. Транскрипты сохранены и запушены. Разборы (.md) добавить вручную."

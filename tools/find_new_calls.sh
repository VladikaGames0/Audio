#!/usr/bin/env bash
# Находит mp3 в корне репозитория, для которых ещё нет файла разбора
# в reviews/<телефон>__*.md. Телефон достаётся из имени файла по шаблону
# ДАТА__ВРЕМЯ__ТЕЛЕФОН__ИМЯ.mp3

set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

shopt -s nullglob
for f in *.mp3; do
  phone=$(echo "$f" | awk -F'__' '{print $3}')
  if ! ls reviews/"${phone}"__*.md >/dev/null 2>&1; then
    echo "$f"
  fi
done

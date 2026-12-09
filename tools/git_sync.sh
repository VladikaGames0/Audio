#!/usr/bin/env bash
# Самовосстанавливающаяся обвязка над git для этого репозитория.
#
# Песочница периодически "засыпает" между сообщениями, и после возврата
# пропадают вещи, которые не являются обычным содержимым файла:
#   - remote "origin" в .git/config (его просто нет после паузы);
#   - права 600 на приватный ключ деплоя (сбрасываются на 644, ssh отказывается
#     читать ключ с "too open" permissions);
#   - symlink'и (например, бинарник python внутри venv) — поэтому отдельный
#     .venv-audio не используется, зависимости ставятся через pip --target.
#
# Этот скрипт чинит всё это перед каждой git-операцией, поэтому его нужно
# вызывать в начале каждого шага, а не один раз за сессию.
#
# Использование:
#   tools/git_sync.sh pull   — почистить состояние, подтянуть origin/main
#   tools/git_sync.sh push   — почистить состояние, запушить текущий main

set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEY="/home/user/workspace/.secrets/github_audio_deploy"
REMOTE_URL="git@github.com:VladikaGames0/Audio.git"

cd "$REPO_DIR"
chmod 600 "$KEY" 2>/dev/null || true
git remote add origin "$REMOTE_URL" 2>/dev/null || true
export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"

case "${1:-}" in
  pull)
    git fetch origin
    git merge --ff-only origin/main
    ;;
  push)
    git fetch origin
    git merge --ff-only origin/main 2>/dev/null || true
    git push origin main
    ;;
  *)
    echo "Usage: $0 {pull|push}" >&2
    exit 1
    ;;
esac

#!/usr/bin/env bash
# Commit the working-tree changes under deploy/ and push to main, retrying
# when another deploy commit got there first. Used by the release, promote
# and rollback workflows.
set -euo pipefail
msg="$1"

git config user.name "busplus-release-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

if git diff --quiet -- deploy; then
  echo "no change - already deployed"
  exit 0
fi
git add deploy
git commit -m "$msg"

for attempt in 1 2 3 4 5; do
  if git push origin HEAD:main; then
    exit 0
  fi
  echo "push rejected (attempt $attempt), rebasing on the new main"
  git pull --rebase origin main
  sleep $((attempt * 2))
done
echo "could not push after 5 attempts" >&2
exit 1

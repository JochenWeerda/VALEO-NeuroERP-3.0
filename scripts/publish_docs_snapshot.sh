#!/usr/bin/env bash
# Publish a generated page through a dedicated branch and PR.
set -euo pipefail

page=$1
branch=$2
title=$3

: "${GH_TOKEN:?GitHub-App-Installationstoken fehlt}"
: "${DOCS_APP_SLUG:?GitHub-App-Slug fehlt}"
gh auth setup-git --hostname github.com
export GH_REPO="$GITHUB_REPOSITORY"

git add -- "$page"
if git diff --cached --quiet -- "$page"; then
  exit 0
fi

bot="${DOCS_APP_SLUG}[bot]"
bot_id=$(gh api "/users/$bot" --jq .id)
git config user.name "$bot"
git config user.email "$bot_id+$bot@users.noreply.github.com"
git commit -m "$title" -- "$page"
python scripts/docs_snapshot_push.py "$branch" "$page"

open_pr=$(gh pr list --base main --head "$branch" --state open --json number --jq '.[0].number // empty')
if [[ -z "$open_pr" ]]; then
  gh pr create --base main --head "$branch" --title "$title" \
    --body "Automatisch erzeugter Doku-Snapshot."
fi

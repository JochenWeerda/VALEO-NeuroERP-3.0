#!/usr/bin/env bash
# Publish a generated page through a dedicated branch and PR.
set -euo pipefail

page=$1
branch=$2
title=$3
ref="refs/heads/$branch"

: "${GH_TOKEN:?GitHub-App-Installationstoken fehlt}"
: "${DOCS_APP_SLUG:?GitHub-App-Slug fehlt}"
gh auth setup-git --hostname github.com
export GH_REPO="$GITHUB_REPOSITORY"

git add -- "$page"
if git diff --cached --quiet -- "$page"; then
  exit 0
fi

# An empty expected value creates the branch only if it still does not exist.
remote=$(git ls-remote --heads origin "$ref")
expected=${remote%%$'	'*}
bot="${DOCS_APP_SLUG}[bot]"
bot_id=$(gh api "/users/$bot" --jq .id)
git config user.name "$bot"
git config user.email "$bot_id+$bot@users.noreply.github.com"
git commit -m "$title" -- "$page"
git push "--force-with-lease=$ref:$expected" origin "HEAD:$ref"

open_pr=$(gh pr list --base main --head "$branch" --state open --json number --jq '.[0].number // empty')
if [[ -z "$open_pr" ]]; then
  gh pr create --base main --head "$branch" --title "$title" \
    --body "Automatisch erzeugter Doku-Snapshot."
fi

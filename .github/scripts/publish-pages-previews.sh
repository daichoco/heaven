#!/usr/bin/env bash
set -euo pipefail

site_dir="$(mktemp -d "$RUNNER_TEMP/pages-site.XXXXXX")"
publish_dir="$RUNNER_TEMP/pages-branch"
open_prs_file="$RUNNER_TEMP/pages-open-prs.tsv"
trap 'git worktree remove --force "$publish_dir" >/dev/null 2>&1 || true; rm -rf "$site_dir" "$publish_dir"' EXIT

git fetch --no-tags --depth=1 origin main
main_sha="$(git rev-parse FETCH_HEAD)"
git archive "$main_sha" docs | tar -x -C "$site_dir" --strip-components=1

gh api --paginate "repos/$GH_REPO/pulls?state=open&per_page=100" \
  --jq '.[] | [.number, (.head.repo.full_name // "")] | @tsv' > "$open_prs_file"

while IFS=$'\t' read -r number head_repo; do
  [[ -n "$number" && "$head_repo" == "$GH_REPO" ]] || continue

  git fetch --no-tags --depth=1 origin "refs/pull/$number/head"
  preview_dir="$site_dir/pr-preview/$number"
  mkdir -p "$preview_dir"
  git archive "$(git rev-parse FETCH_HEAD)" docs \
    | tar -x -C "$preview_dir" --strip-components=1
done < "$open_prs_file"

if git ls-remote --exit-code origin refs/heads/gh-pages >/dev/null 2>&1; then
  git fetch --no-tags origin gh-pages
  git worktree add -B gh-pages "$publish_dir" origin/gh-pages
else
  git worktree add --orphan -b gh-pages "$publish_dir"
fi

git -C "$publish_dir" config user.name "github-actions[bot]"
git -C "$publish_dir" config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git -C "$publish_dir" rm -r --ignore-unmatch -- .
cp -a "$site_dir"/. "$publish_dir"/
touch "$publish_dir/.nojekyll"
git -C "$publish_dir" add --all

if ! git -C "$publish_dir" diff --cached --quiet; then
  git -C "$publish_dir" commit \
    -m "Publish GitHub Pages and PR previews" \
    -m "Co-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>"
  git -C "$publish_dir" push origin gh-pages
fi

update_preview_comment() {
  local number="$1"
  local body="$2"
  local comment_id

  comment_id="$(
    gh api --paginate "repos/$GH_REPO/issues/$number/comments?per_page=100" \
      --jq '.[] | select(.body != null and (.body | contains("<!-- pages-preview -->"))) | .id' \
      | awk 'NR == 1 { first = $0 } END { print first }'
  )"

  if [[ -n "$comment_id" ]]; then
    gh api --method PATCH "repos/$GH_REPO/issues/comments/$comment_id" -f body="$body" >/dev/null
  elif [[ "$body" == *"プレビューは削除されました"* ]]; then
    return
  else
    gh api --method POST "repos/$GH_REPO/issues/$number/comments" -f body="$body" >/dev/null
  fi
}

while IFS=$'\t' read -r number head_repo; do
  [[ -n "$number" && "$head_repo" == "$GH_REPO" ]] || continue
  comment_body="$(printf '<!-- pages-preview -->\n📱 PRプレビュー: %s/pr-preview/%s/' \
    "$GH_PAGES_URL" "$number")"
  update_preview_comment "$number" "$comment_body"
done < "$open_prs_file"

if [[ "$GH_EVENT_NAME" == "pull_request_target" && "$GH_PR_ACTION" == "closed" ]]; then
  update_preview_comment "$GH_PR_NUMBER" "$(printf '<!-- pages-preview -->\nこのPRのプレビューは削除されました。')"
fi

{
  echo "## GitHub Pages preview deployment"
  echo
  echo "公開元を **Settings → Pages → Deploy from a branch → \`gh-pages\` / \`/(root)\`** に設定してください。"
  echo "本番ページのURLは変わりません。PRごとのURLは \`/pr-preview/<番号>/\` です。"
} >> "$GITHUB_STEP_SUMMARY"

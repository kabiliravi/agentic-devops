#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Publish the repository's wiki source folder to its GitHub wiki.
# Without --yes this shows what would change and pushes nothing.
#
# Usage: publish_wiki.sh [--repo-dir <dir>] [--owner <o> --repo <r>]
#                        [--branch main] [--wiki-url <url>] [--force] [--yes]
#   --force  overwrite pages that were edited on the wiki website since the
#            last sync (they are otherwise reported and the sync stops)
# Exit codes: 0 ok, 1 error, 3 wiki not initialized yet, 4 web edits found.
set -euo pipefail

usage() { sed -n '3,10p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 1; }

repo_dir="." owner="" repo="" branch="" wiki_url="" force=false confirm=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo-dir) repo_dir="${2:-}"; shift 2 ;;
    --owner) owner="${2:-}"; shift 2 ;;
    --repo) repo="${2:-}"; shift 2 ;;
    --branch) branch="${2:-}"; shift 2 ;;
    --wiki-url) wiki_url="${2:-}"; shift 2 ;;
    --force) force=true; shift ;;
    --yes) confirm=true; shift ;;
    -h|--help) usage ;;
    *) echo "error: unknown argument: $1" >&2; usage ;;
  esac
done

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Pick a Python that actually runs (on Windows, python3 may be a Store stub).
py=""
for candidate in python3 python py; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import sys" >/dev/null 2>&1; then
    py="$candidate"; break
  fi
done
[[ -n "$py" ]] || { echo "error: Python 3 is required" >&2; exit 1; }

git -C "$repo_dir" rev-parse --git-dir >/dev/null 2>&1 || { echo "error: $repo_dir is not a git repository" >&2; exit 1; }

if [[ -z "$owner" || -z "$repo" ]]; then
  origin="$(git -C "$repo_dir" remote get-url origin 2>/dev/null || true)"
  if [[ "$origin" =~ github\.com[:/]+([^/]+)/([^/]+)$ ]]; then
    owner="${owner:-${BASH_REMATCH[1]}}"
    repo="${repo:-${BASH_REMATCH[2]%.git}}"
  fi
fi
[[ -n "$owner" && -n "$repo" ]] || { echo "error: cannot tell owner/repo; pass --owner and --repo" >&2; exit 1; }
wiki_url="${wiki_url:-https://github.com/$owner/$repo.wiki.git}"
source_sha="$(git -C "$repo_dir" rev-parse HEAD)"

# 1. Check the source before touching anything.
sync_args=(--repo-dir "$repo_dir" --owner "$owner" --repo "$repo")
[[ -n "$branch" ]] && sync_args+=(--branch "$branch")
"$py" "$script_dir/wiki_sync.py" "${sync_args[@]}" >/dev/null

# 2. Clone the wiki (full history: it is small and the edit check needs it).
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
if ! git clone -q "$wiki_url" "$work/wiki" 2>/dev/null; then
  echo "error: cannot clone the wiki for $owner/$repo. Check access, connectivity and wiki initialization." >&2
  exit 1
fi
wiki="$work/wiki"
first_ref="$(git -C "$wiki" for-each-ref --count=1 --format='%(refname)')"
if [[ -z "$first_ref" ]]; then
  echo "The wiki for $owner/$repo is not available yet." >&2
  echo "GitHub creates the wiki's git repository only after the first page is saved on the website:" >&2
  echo "  1. Make sure Wikis are enabled: Settings > General > Features > Wikis" >&2
  echo "     (private repositories need a paid plan for wikis)." >&2
  echo "  2. Open https://github.com/$owner/$repo/wiki, click 'Create the first page', and Save." >&2
  echo "     Any content works; this sync replaces it." >&2
  echo "  3. Run this again." >&2
  exit 3
fi

# 3. Stop if someone edited the wiki on the website since the last sync.
web_edits=0
last_sync="$(git -C "$wiki" log -1 --format=%H --grep='^Synced-From: ')"
if [[ -n "$last_sync" ]]; then
  web_edits="$(git -C "$wiki" rev-list --count "$last_sync..HEAD")"
  if [[ "$web_edits" -gt 0 ]]; then
    echo "The wiki has $web_edits commit(s) made outside this sync since the last publish:" >&2
    git -C "$wiki" log --format='  %h %an: %s' "$last_sync..HEAD" >&2
    git -C "$wiki" diff --stat "$last_sync" HEAD | sed 's/^/  /' >&2
    if [[ "$force" != true ]]; then
      echo "Copy those changes into the wiki source folder first, or re-run with --force to overwrite them." >&2
      exit 4
    fi
    echo "--force given: these edits will be overwritten." >&2
  fi
else
  echo "First sync: the wiki's current pages will be replaced by the source folder."
fi

# 4. Render and show the result.
"$py" "$script_dir/wiki_sync.py" "${sync_args[@]}" --wiki-dir "$wiki"
git -C "$wiki" add -A
if git -C "$wiki" diff --cached --quiet; then
  if [[ -n "$last_sync" && "$web_edits" -eq 0 ]]; then
    echo "Wiki is already up to date: https://github.com/$owner/$repo/wiki"
    exit 0
  fi
  echo "Pages match. Publishing will record a new sync checkpoint."
else
  status=$?
  [[ "$status" -eq 1 ]] || exit 1
  echo "Changes to https://github.com/$owner/$repo/wiki:"
  git -C "$wiki" diff --cached --stat | sed 's/^/  /'
fi

if [[ "$confirm" != true ]]; then
  echo
  echo "Preview only. Re-run with --yes to publish."
  exit 0
fi

# 5. Commit and push.
name="$(git -C "$repo_dir" config user.name || true)"
email="$(git -C "$repo_dir" config user.email || true)"
if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
  name="github-actions[bot]"
  email="41898282+github-actions[bot]@users.noreply.github.com"
elif [[ -z "$name" || -z "$email" ]]; then
  if command -v gh >/dev/null 2>&1 && login="$(gh api user --jq .login 2>/dev/null)"; then
    name="${name:-$login}"
    email="${email:-$(gh api user --jq .id)+$login@users.noreply.github.com}"
  else
    echo "error: set git user.name and user.email first" >&2
    exit 1
  fi
fi
git -C "$wiki" -c user.name="$name" -c user.email="$email" commit -q --allow-empty \
  -m "Sync wiki from $owner/$repo@${source_sha:0:12}" -m "Synced-From: $source_sha"
git -C "$wiki" push -q origin HEAD
echo "Published: https://github.com/$owner/$repo/wiki"

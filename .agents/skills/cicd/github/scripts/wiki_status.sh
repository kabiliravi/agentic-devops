#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Read-only: report whether a repository's wiki is enabled and initialized,
# and print its correct URLs. With --enable (after the user agrees), turn the
# Wikis feature on.
#
# Usage: wiki_status.sh <owner/repo | github.com/owner/repo> [--enable]
set -euo pipefail

[[ $# -ge 1 ]] || { echo "Usage: $0 <owner/repo> [--enable]" >&2; exit 1; }
slug="$1"
slug="${slug#http://}"; slug="${slug#https://}"; slug="${slug#www.}"; slug="${slug#github.com/}"
slug="${slug%.git}"; slug="${slug%/}"
slug="${slug%/wiki}"; slug="${slug%.wiki}"
owner="${slug%%/*}"; repo="${slug#*/}"; repo="${repo%%/*}"
[[ -n "$owner" && -n "$repo" && "$owner" != "$slug" ]] || { echo "error: expected owner/repo" >&2; exit 1; }

command -v gh >/dev/null 2>&1 || { echo "error: GitHub CLI (gh) is not installed" >&2; exit 1; }
info="$(gh api "repos/$owner/$repo" --jq '[.has_wiki, .private, .default_branch] | @tsv' 2>/dev/null)" \
  || { echo "error: repository $owner/$repo not found or not visible" >&2; exit 1; }
IFS=$'\t' read -r has_wiki private default_branch <<<"$info"

if [[ "${2:-}" == "--enable" && "$has_wiki" != "true" ]]; then
  gh repo edit "$owner/$repo" --enable-wiki >/dev/null
  has_wiki="true"
  echo "Wikis feature enabled."
fi

if git ls-remote "https://github.com/$owner/$repo.wiki.git" >/dev/null 2>&1; then
  initialized="yes"
else
  initialized="no"
fi

echo "repository:      $owner/$repo (private: $private, default branch: $default_branch)"
echo "wiki_enabled:    $has_wiki"
echo "wiki_initialized: $initialized"
echo "wiki_page:       https://github.com/$owner/$repo/wiki"
echo "wiki_git:        https://github.com/$owner/$repo.wiki.git"
echo "page_url_form:   https://github.com/$owner/$repo/wiki/<Page-Name>"

if [[ "$has_wiki" != "true" ]]; then
  echo "next: enable Wikis (Settings > General > Features, or re-run with --enable)."
  if [[ "$private" == "true" ]]; then
    echo "note: wikis in private repositories need GitHub Pro, Team or Enterprise."
  fi
elif [[ "$initialized" != "yes" ]]; then
  echo "next: open https://github.com/$owner/$repo/wiki, click 'Create the first page', and Save."
  echo "      GitHub only creates the wiki's git repository after that first save."
fi

#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Create a GitHub repository from a scaffolded local folder and push it.
# Without --yes this only prints the plan (preview); nothing is changed.
#
# Usage:
#   create_repo.sh --owner <owner> --name <name> --source <dir>
#                  [--visibility private|internal|public] [--description "..."]
#                  [--license <spdx-key>] [--topic <topic>]... [--wiki] [--yes]
#   --wiki  enable the Wikis feature and print how to initialize the wiki
set -euo pipefail

usage() {
  sed -n '3,11p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 1
}

owner="" name="" source_dir="" visibility="private" description="" license="" confirm=false wiki=false
topics=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --owner) owner="${2:-}"; shift 2 ;;
    --name) name="${2:-}"; shift 2 ;;
    --source) source_dir="${2:-}"; shift 2 ;;
    --visibility) visibility="${2:-}"; shift 2 ;;
    --description) description="${2:-}"; shift 2 ;;
    --license) license="${2:-}"; shift 2 ;;
    --topic) topics+=("${2:-}"); shift 2 ;;
    --wiki) wiki=true; shift ;;
    --yes) confirm=true; shift ;;
    -h|--help) usage ;;
    *) echo "error: unknown argument: $1" >&2; usage ;;
  esac
done

owner="${owner#http://}"; owner="${owner#https://}"; owner="${owner#www.}"
owner="${owner#github.com/}"; owner="${owner%%/*}"

[[ -n "$owner" && -n "$name" && -n "$source_dir" ]] || usage
[[ "$owner" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,37}[A-Za-z0-9])?$ ]] || { echo "error: invalid owner '$owner'" >&2; exit 1; }
[[ "$name" =~ ^[A-Za-z0-9._-]{1,100}$ && "$name" != "." && "$name" != ".." ]] || { echo "error: invalid repository name '$name'" >&2; exit 1; }
case "$visibility" in private|internal|public) ;; *) echo "error: visibility must be private, internal or public" >&2; exit 1 ;; esac
[[ -z "$license" || "$license" =~ ^[a-z0-9.-]+$ ]] || { echo "error: license must be an SPDX key such as lgpl-3.0" >&2; exit 1; }
for t in "${topics[@]+"${topics[@]}"}"; do
  [[ "$t" =~ ^[a-z0-9][a-z0-9-]{0,49}$ ]] || { echo "error: invalid topic '$t' (lowercase, digits, hyphens, max 50)" >&2; exit 1; }
done
[[ -d "$source_dir" ]] || { echo "error: source directory '$source_dir' does not exist" >&2; exit 1; }
[[ -f "$source_dir/README.md" ]] || { echo "error: $source_dir/README.md is missing; run scaffold_repo.py first" >&2; exit 1; }

# Refuse to push likely secrets.
suspicious="$(find "$source_dir" -path "$source_dir/.git" -prune -o -type f \( -name '.env' -o -name '.env.*' ! -name '.env.example' -o -name '*.pem' -o -name '*.key' -o -name '*.tfstate' -o -name '*.tfvars' -o -name 'kubeconfig*' -o -name 'id_rsa*' -o -name 'id_ed25519*' \) -print)"
if [[ -n "$suspicious" ]]; then
  echo "error: refusing to push files that commonly contain secrets:" >&2
  echo "$suspicious" >&2
  exit 1
fi

if [[ -z "$description" ]]; then
  description="$(awk 'NR>1 && NF && !/^#/ && !/^<!--/ {print; exit}' "$source_dir/README.md")"
fi
description="${description:0:350}"

echo "Plan:"
echo "  repository:  $owner/$name"
echo "  visibility:  $visibility"
echo "  description: $description"
echo "  license:     ${license:-none}"
echo "  topics:      ${topics[*]:-none}"
echo "  source:      $source_dir ($(find "$source_dir" -path "$source_dir/.git" -prune -o -type f -print | wc -l | tr -d ' ') files)"
if [[ "$wiki" == true ]]; then
  echo "  wiki:        enabled (source: docs/wiki)"
else
  echo "  wiki:        GitHub default, not set up"
fi
echo "  branch:      main"

if [[ "$confirm" != true ]]; then
  echo
  echo "Preview only. Re-run with --yes after the user confirms this exact plan."
  exit 0
fi

command -v gh >/dev/null 2>&1 || { echo "error: GitHub CLI (gh) is not installed" >&2; exit 1; }
command -v git >/dev/null 2>&1 || { echo "error: git is not installed" >&2; exit 1; }
me="$(gh api user --jq .login)" || { echo "error: gh is not signed in" >&2; exit 1; }

if gh api "repos/$owner/$name" --jq .full_name >/dev/null 2>&1; then
  echo "error: $owner/$name already exists; choose another name" >&2
  exit 1
fi

if [[ -n "$license" && ! -f "$source_dir/LICENSE" ]]; then
  holder="$(gh api user --jq '.name // .login')"
  if [[ "$owner" != "$me" ]]; then holder="$owner"; fi
  gh api "licenses/$license" --jq .body >"$source_dir/LICENSE" || { echo "error: unknown license '$license'" >&2; rm -f "$source_dir/LICENSE"; exit 1; }
  year="$(date +%Y)"
  sed -i.bak -e "s/\[year\]/$year/g" -e "s/\[yyyy\]/$year/g" -e "s/\[fullname\]/${holder//\//\\/}/g" -e "s/\[name of copyright owner\]/${holder//\//\\/}/g" "$source_dir/LICENSE"
  rm -f "$source_dir/LICENSE.bak"
fi

user_id="$(gh api user --jq .id)"
author_name="$(gh api user --jq '.name // .login')"
author_email="$(git -C "$source_dir" config user.email 2>/dev/null || true)"
[[ -n "$author_email" ]] || author_email="${user_id}+${me}@users.noreply.github.com"

if [[ ! -d "$source_dir/.git" ]]; then
  git -C "$source_dir" init -q -b main
fi
git -C "$source_dir" add -A
if ! git -C "$source_dir" rev-parse --verify -q HEAD >/dev/null; then
  git -C "$source_dir" -c user.name="$author_name" -c user.email="$author_email" \
    commit -q -m "Initial commit: scaffold $name"
fi
git -C "$source_dir" branch -M main

# In CI the token comes from GH_TOKEN; let git push through gh's credentials.
if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
  gh auth setup-git
fi

gh repo create "$owner/$name" "--$visibility" --description "$description" \
  --source "$source_dir" --remote origin --push

for t in "${topics[@]+"${topics[@]}"}"; do
  gh repo edit "$owner/$name" --add-topic "$t" >/dev/null
done

echo
if [[ "$wiki" == true ]]; then
  gh repo edit "$owner/$name" --enable-wiki >/dev/null || echo "warning: could not enable Wikis (private repositories need a paid plan)" >&2
fi

echo
echo "Created https://github.com/$owner/$name"
gh repo view "$owner/$name" --json nameWithOwner,visibility,defaultBranchRef --jq '"verified: \(.nameWithOwner) \(.visibility) default=\(.defaultBranchRef.name)"'

if [[ "$wiki" == true ]]; then
  echo
  echo "Wiki: GitHub creates the wiki only after its first page is saved on the website."
  echo "  1. Open https://github.com/$owner/$name/wiki and click 'Create the first page', then Save."
  echo "  2. Set WIKI_TOKEN in repository Actions secrets to a classic PAT with wiki write access."
  echo "  3. Re-run Actions > Wiki sync (https://github.com/$owner/$name/actions/workflows/wiki-sync.yml)."
  echo "  Wiki git URL: https://github.com/$owner/$name.wiki.git"
fi

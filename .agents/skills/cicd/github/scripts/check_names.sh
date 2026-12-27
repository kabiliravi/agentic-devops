#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Read-only: validate candidate repository names and check whether each is free
# under the owner. A private repository you cannot see may still hold a name,
# so "available" means "not visible to you"; creation is the final check.
#
# Usage: check_names.sh <owner> <name> [<name>...]
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <owner> <name> [<name>...]" >&2
  exit 1
fi

owner="$1"
owner="${owner#http://}"; owner="${owner#https://}"; owner="${owner#www.}"
owner="${owner#github.com/}"; owner="${owner%%/*}"
shift

command -v gh >/dev/null 2>&1 || { echo "error: GitHub CLI (gh) is not installed" >&2; exit 1; }
gh_ok=true
gh api user --jq .login >/dev/null 2>&1 || gh_ok=false

printf '%-40s %s\n' "NAME" "STATUS"
for name in "$@"; do
  if [[ ! "$name" =~ ^[A-Za-z0-9._-]{1,100}$ || "$name" == "." || "$name" == ".." ]]; then
    printf '%-40s %s\n' "$name" "invalid (use letters, digits, '-', '_', '.'; max 100)"
    continue
  fi
  if [[ ! "$name" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
    note=" (valid, but lowercase-hyphenated is recommended)"
  else
    note=""
  fi
  if [[ "$gh_ok" != true ]]; then
    printf '%-40s %s\n' "$name" "unchecked: gh not signed in$note"
    continue
  fi
  if gh api "repos/$owner/$name" --jq .full_name >/dev/null 2>&1; then
    printf '%-40s %s\n' "$name" "taken"
  else
    printf '%-40s %s\n' "$name" "available$note"
  fi
done

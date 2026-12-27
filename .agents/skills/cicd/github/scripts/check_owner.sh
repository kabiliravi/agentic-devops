#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Read-only: confirm the signed-in GitHub account and whether it can create
# repositories under the given owner (personal account or organization).
#
# Usage: check_owner.sh <owner | github.com/owner | https://github.com/owner>
# Exit codes: 0 = can create, 2 = cannot or unknown, 1 = usage/auth error.
set -euo pipefail

usage() {
  echo "Usage: $0 <owner | github.com/owner | https://github.com/owner>" >&2
  exit 1
}

[[ $# -eq 1 ]] || usage

normalize_owner() {
  local raw="$1"
  raw="${raw#http://}"
  raw="${raw#https://}"
  raw="${raw#www.}"
  raw="${raw#github.com/}"
  raw="${raw%%/*}"
  printf '%s' "$raw"
}

owner="$(normalize_owner "$1")"
if [[ ! "$owner" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,37}[A-Za-z0-9])?$ ]]; then
  echo "error: '$owner' is not a valid GitHub user or organization name" >&2
  exit 1
fi

command -v gh >/dev/null 2>&1 || { echo "error: GitHub CLI (gh) is not installed" >&2; exit 1; }

if ! me="$(gh api user --jq .login 2>/dev/null)"; then
  echo "error: gh is not signed in. Run 'gh auth login' (or set GH_TOKEN from a secret store)." >&2
  exit 1
fi

if ! owner_type="$(gh api "users/$owner" --jq .type 2>/dev/null)"; then
  echo "error: owner '$owner' was not found on GitHub" >&2
  exit 1
fi

echo "signed_in_as: $me"
echo "owner: $owner"
echo "owner_type: $owner_type"

if [[ "$owner_type" == "User" ]]; then
  owner_lc="$(printf '%s' "$owner" | tr '[:upper:]' '[:lower:]')"
  me_lc="$(printf '%s' "$me" | tr '[:upper:]' '[:lower:]')"
  if [[ "$owner_lc" == "$me_lc" ]]; then
    echo "can_create: yes (personal account of the signed-in user)"
    exit 0
  fi
  echo "can_create: no (repositories can only be created in your own personal account, '$me')"
  exit 2
fi

# Organization: needs membership; 'read:org' scope gives the most accurate answer.
membership="$(gh api "user/memberships/orgs/$owner" --jq '.state + " " + .role' 2>/dev/null || true)"
if [[ -z "$membership" ]]; then
  echo "membership: unknown (not a member, or token lacks read:org scope)"
  echo "can_create: unknown; ask an org owner, or run 'gh auth refresh -s read:org' and retry"
  exit 2
fi
echo "membership: $membership"

state="${membership%% *}"
role="${membership##* }"
if [[ "$state" != "active" ]]; then
  echo "can_create: no (membership is not active)"
  exit 2
fi
if [[ "$role" == "admin" ]]; then
  echo "can_create: yes (organization owner)"
  exit 0
fi

members_can="$(gh api "orgs/$owner" --jq '.members_can_create_repositories // empty' 2>/dev/null || true)"
case "$members_can" in
  true)  echo "can_create: yes (members may create repositories)"; exit 0 ;;
  false) echo "can_create: no (org restricts repository creation to owners)"; exit 2 ;;
  *)     echo "can_create: likely; org policy not visible to this token, creation may still be refused"; exit 0 ;;
esac

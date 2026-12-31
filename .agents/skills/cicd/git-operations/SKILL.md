---
name: git-operations
description: Browse GitHub, GitLab and Bitbucket workspaces, inspect remote files, and manage Git checkouts and GitHub Actions. Use to recall repositories, clone, stage, commit, pull, push, configure secure authentication or review and run workflows.
---

# Git operations

SPDX-License-Identifier: GPL-3.0-only

## When to use

Operate on one trusted repository per command. Use the [menu guide](README.md)
for local or SSH execution, saved targets, AI help and credential recovery.

## Prerequisites

Python 3.10+, Git and a trusted PATH. GitHub Actions requires authenticated gh
on the selected host. HTTPS storage requires a supported OS credential helper.
SSH requires a verified host key and an authorized key or agent.

## Inputs to gather

Confirm the host, clean repository URL, checkout, branch, change scope, identity,
recovery plan, production effects and authorization. Never request tokens in chat.

## Steps

1. Run `python -B scripts/cli.py` from this folder. Verify the host and use H.
2. Use W to browse workspaces and clone or reuse a repository, E for named remotes, J for local files or O for a remote snapshot. Use N to choose a repository, S for status or A for GitHub Actions.
3. Review each commented command and its impact against the [plan](references/plan.md).
   Approve each intended write separately. Resolve pending work before another write.

## Verification

Check branch, staged summary, new commit ID and remote branch SHA. Reopen
Actions to verify the selected run ID, ref, status and conclusion. A successful
dispatch only confirms acceptance. Offline tests cover Git with a local bare remote
and simulated authentication and workflow calls.

## Rollback

Preserve uncommitted work and prior commit IDs. With approval unstage selected paths
or revert published commits using a new reviewed commit. Never force push or erase
a checkout. Cancel only the selected active run. Deployment rollback is separate.

## Safety notes

Obtain explicit confirmation before destructive or production-affecting actions.
Review Git hooks, aliases, submodules and checkout configuration on trusted hosts.
Do not store secrets in URLs, logs, history, commit messages or AI prompts.
Verify backups before risky changes. Never weaken SSH or TLS checks.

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
2. Choose the provider, then C to clone, L for an existing checkout, H for history or W for a workspace. Check the remote URL and checkout before choosing an operation. Use T from provider selection for the full Git tools menu.
3. Review each commented command and its impact against the [plan](references/plan.md).
   Approve each intended write separately. Resolve pending work before another write.

## Provider authentication

Choose K on a supported provider or repository. Use D to check the current
OS account and storage, N to verify and optionally save a token, and G/A/T
for SSH key creation, agent loading and host verification. See the
[sign-in guide](README.md#provider-sign-in-and-troubleshooting).
Test the specific repository before switching origin. Never request a token in chat.

## Git write diagnostics

Use Y on a checkout for the [diagnostic script](scripts/git_check.py).
D inspects the checkout. L tests the write sequence locally with a disposable
receiver. R requires explicit publication approval and may trigger CI.
Inspect the resulting branch and compare commit IDs. Preserve existing locks
and unrelated changes. Use the [operator guide](README.md#diagnose-staging-and-verify-git-writes)
for review and cleanup.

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

## Repository selection

Before provider selection, L lists all clones and H includes saved URLs. Inside a provider both start filtered.
In the grid use P for provider, L for local path, U for remote URL, / for any column and F to reset filters.
Use A to import a parent or R for nested folders. Verify the selected origin before operations.
D removes one history row and C clears all providers after confirmation. Keep local files intact.

## Working files

Use W on the selected checkout to [review and edit working files](README.md#edit-working-files-and-commit-a-selection).
Keep snapshots immutable. Start in preview, opt into editing with E and save with Ctrl+S.
Review literal paths and diffs before staging or committing. Push publishes the entire branch.
Use + and - to check the current scope or clear marks. C groups checkout changes by folder.
Review paths before bulk writes. F fetches origin, K previews incoming commits, and Y
fast-forwards the current branch after approval. Marks apply only to file operations.
M uses checked fully staged paths. Tab edits the optional comment. Enter reviews and Y commits.
Z opens the latest run and Ctrl+G opens history. Use F4 or /ai draft only with explicit approval to
send the reviewed staged diff excerpt. Never send credentials or unrelated content.

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.

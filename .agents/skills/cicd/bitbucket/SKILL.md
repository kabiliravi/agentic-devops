---
name: bitbucket
description: Explore Bitbucket Cloud REST APIs with a scoped token and verify repository SSH access keys. Use to create a Jenkins SSH credential for a Git checkout or register an existing Ed25519 public key.
---

# Bitbucket Cloud

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## When to use

Use repository access keys for read-only Jenkins checkouts. Use the separate REST explorer for account, repository and pipeline operations.

## Prerequisites

Python 3.10+ for standalone Bitbucket operations. Jenkins linking uses
Python 3.11+ on the workstation, the sibling Jenkins skill and OpenSSH.
The trusted Linux VM needs an active jenkins.service, a jenkins account,
Python 3.8+, ssh-keygen and a local HTTP Jenkins listener. Require SSH
Credentials, Git and Credentials/View and Create access. The administrator
fallback needs sudo permission to run Python as jenkins.

## Inputs to gather

Confirm the controller, existing Jenkins folder (blank for global scope),
workspace/repository, label, approved operators and recovery plan.
Use a scoped Bitbucket Cloud API token with admin:repository:bitbucket
and write:ssh-key:bitbucket. Enter it only at the hidden prompt.
The Jenkins API token is separate.

## Steps

Choose E or Ctrl+R for the [REST explorer](README.md#rest-explorer). Use only scopes necessary for the operation.
Launch sh start.sh or start.bat. J links Jenkins, L lists key fingerprints,
A registers a public .pub file, D checks local tools and P shows recovery.
From Jenkins home choose B, or G then B while connected. During new Pipeline creation B
at Git authentication fills in the SSH URL and credential ID automatically.

Verify the SSH host fingerprint and hostname. If direct jenkins login is
unavailable, provide an administrator login. Enter uses sudo as jenkins.
E optionally changes the service account password and restricted shell
when the server already permits password login. See the recovery guide.

Review the default jenkins-creds ID. Confirm GENERATE followed by the ID
to generate or reuse the Jenkins host key pair and store the SSH credential.
Choose A for the Bitbucket API or copy the displayed public line into
Repository settings > Access keys. Confirm ADD followed by the repository
to register only its public key. Enter cancels a confirmation.

See [guided review and run history](README.md#guided-review-and-run-history) for action review, local evidence and AI assistance. Verify pending operations before retrying.

## Verification

Compare fingerprints and check the readback of both stores. Jenkins ID
visibility alone does not prove checkout access. Verify the Git host key
independently on the actual agent. Existing HTTPS jobs require an SSH
clone URL and SSH credential ID before they can use this key.

## Rollback

Follow the [recovery guide](references/plan.md). Removing shared access
can disrupt builds. Do not delete a key used by another job.

## Safety notes

Verify targets and permissions before reading or writing. Confirm backups
and tested recovery. Approve each change independently. Never log private
keys or tokens. Trust only reviewed tools and code. Service changes require
explicit approval. The unencrypted private key persists under the service
account home and in Jenkins Credentials. Keep the host and jobs trusted.
The SSH session prompts for the Jenkins web token on the host. The
Bitbucket API token is entered locally. Never give either token to a job.

## Encrypted login

After a successful supported login, type SAVE to remember the account and token
for that service and target. Press Enter to skip. On later logins, choose U
(or Enter) to reuse, N to replace after verification, O for one session, or
F then FORGET to delete the local copy. Clearing resume data is separate.
For Git checkout tokens, Jenkins verifies credential creation. Run a checkout
to confirm repository access.

The CLI stores encrypted records under ~/.local/state/skill-cli-vault using
Windows user DPAPI or Linux systemd-creds --user. Without a working backend
it cannot save. Set SKILL_NO_VAULT=1 for one-time entry. Only save on trusted
accounts, since processes running as that user can decrypt records.
Verify the endpoint before reuse, especially when forwarding a local port.
Remote Jenkins API login requires explicit HTTP approval each session before vault
access. SAVE remembers the login for that exact URL. Local encryption leaves the
network connection exposed. Prefer HTTPS or a verified SSH tunnel.
The OS manages key protection. No application key pair or token belongs in Git.
Sudo, provisioning passwords and external CLI logins remain separate.

## Guided operation reference

[Follow the walkthrough and trace LangChain and LangGraph](README.md#guided-operations-and-ai). Use **!** on this skill in the parent launcher. Keep operational approvals separate from AI suggestions.

---

[GPL v3 only](../../../../LICENSE)

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.

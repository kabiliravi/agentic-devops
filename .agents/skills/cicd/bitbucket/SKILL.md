---
name: bitbucket
description: Register and verify read-only Bitbucket Cloud repository SSH access keys. Use to create a Jenkins SSH credential for a Git checkout or register an existing Ed25519 public key.
---

# Bitbucket Cloud

## When to use

Use repository access keys for read-only Jenkins checkouts. Personal account
keys and write access are outside this workflow.

## Prerequisites

Python 3.10+ for the standalone launcher. Jenkins linking requires Python
3.11+, the sibling Jenkins skill and OpenSSH ssh-keygen on the workstation.
Use a trusted workstation and a private temporary directory. The Jenkins
controller needs SSH Credentials, Git and credential View/Create access.
Use Jenkins HTTPS or a verified SSH tunnel on numeric loopback.

## Inputs to gather

Confirm the controller, existing Jenkins folder (blank for global scope),
workspace/repository, label, approved operators and recovery plan.
Use a scoped Bitbucket Cloud API token with admin:repository:bitbucket
and write:ssh-key:bitbucket. Enter it only at the hidden prompt.
The Jenkins API token is separate.

## Steps

Launch sh start.sh or start.bat. J links Jenkins, L lists key fingerprints,
A registers a public .pub file, D checks local tools and P shows recovery.
From connected Jenkins choose G then B. During new Pipeline creation B
at Git authentication fills in the SSH URL and credential ID automatically.

Review the default jenkins-creds ID. Confirm GENERATE followed by the ID
to store a new Jenkins SSH credential. Confirm ADD followed by the repository
to register only its public key. Enter cancels a confirmation.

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
explicit approval. The workstation briefly holds an unencrypted private
key in a private temporary folder. Only public receipts are retained after
normal cleanup. Review local temporary storage after crashes.

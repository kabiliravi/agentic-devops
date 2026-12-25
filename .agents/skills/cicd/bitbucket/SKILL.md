---
name: bitbucket
description: Register and verify read-only Bitbucket Cloud repository SSH access keys. Use to create a Jenkins SSH credential for a Git checkout or register an existing Ed25519 public key.
---

# Bitbucket Cloud

## When to use

Use repository access keys for read-only Jenkins checkouts. Personal account
keys and write access are outside this workflow.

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

# Setup and recovery

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

Use a repository access key in Bitbucket Cloud, under Repository settings,
Access keys. A personal SSH key has a different scope. Choose a dedicated
Jenkins folder whenever possible. Check both inventories before changes.

The SSH helper runs on Linux as jenkins. Verify the hostname and the local
Jenkins listener, usually port 8080. Only the VM's numeric loopback address
receives the Jenkins API token and private key. Use the public line beginning
with ssh-ed25519 for manual registration. Never paste the private file.

Prefer the default sudo workflow to keep the service account locked. E is
optional. It requires a verified administrator session and RESET confirmation
before sudo passwd jenkins. Store the password in a password manager.
This option can change nologin or false to /bin/bash. Keep a separate
administrator session open and record the original shell and account
lock state. A password reset cannot recover the old password. To undo,
restore the prior shell and lock state under administrator supervision.
No changes are made to sshd policy. Server restrictions may still deny
direct login. Reconnect as an administrator and use sudo if necessary.

Keys persist under the jenkins home in .ssh/bitbucket-jenkins-creds/
for the default label. id_ed25519 is private. id_ed25519.pub is public.
The repository marker prevents reusing the same label for another repo.
If interrupted, check both services. Repeat with the same machine, folder,
repository and label. The helper verifies the key pair and compares the
stored credential description fingerprint before returning the public key.
That receipt cannot detect an administrator replacing the credential behind
an unchanged description. Stop and investigate any unexpected changes.
If migrating an older workstation-generated credential, choose a fresh
ID and retire the old one only after verifying the new checkout.

To revoke, identify dependent jobs, restore their previous credential and
URL, then remove the specific repository access key and Jenkins credential
with administrator approval. Review audit events. Revoke bootstrap API
tokens when finished. Never disable SSH host key verification.

See [Bitbucket repository keys](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-deployments/)
and [Jenkins Git checkout](https://www.jenkins.io/doc/pipeline/steps/git/).

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)

# Setup and recovery

Use a repository access key in Bitbucket Cloud, under Repository settings,
Access keys. A personal SSH key has a different scope. Choose a dedicated
Jenkins folder whenever possible. Check both inventories before changes.

For remote HTTP Jenkins, use the Jenkins login menu's SSH tunnel option or
a verified tunnel to the intended host. Use the numeric loopback URL. Never
send a private key or API token across unencrypted remote HTTP.

If interrupted, inspect Jenkins Credentials and Bitbucket Access keys.
Repeat J with the original controller URL, folder, repository and ID.
The local public receipt is under ~/.local/state/skill-cli/bitbucket.
Verify the credential has not been replaced before confirming RESUME.
An existing matching registration needs no second upload. If ID ownership
or fingerprint is uncertain, stop and review with the service owner.
If creation failed before Jenkins stored the credential, reconcile the
receipt and use a fresh ID. No automatic overwrite or deletion is attempted.

To revoke, identify dependent jobs, restore their previous credential and
URL, then remove the specific repository access key and Jenkins credential
with administrator approval. Review audit events. Revoke bootstrap API
tokens when finished. Never disable SSH host key verification.

See [Bitbucket repository keys](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-deployments/)
and [Jenkins Git checkout](https://www.jenkins.io/doc/pipeline/steps/git/).

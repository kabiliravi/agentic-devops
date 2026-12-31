# Windows development setup

1. Check the [vendor requirements](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-windows/) against the selected version. Check project compatibility and inspect custom installations outside PATH.
2. Review `sc.exe qc MongoDB`, service account, configuration, loopback binding, storage and backups. Stop if ownership or compatibility is unknown. A successful ping may belong to a standalone instance.
3. On a clean host review the WinGet package and publisher. Select the MongoDB service in the installer. Skip optional components unless needed. Start an existing service only after reviewing its data path.
4. Reopen the terminal to refresh PATH. Repeat M for the shell if needed. On failure inspect the service log locally, repair through the original installer and reconcile pending work before another attempt.
5. Confirm the ping with H. See [rollback](../SKILL.md#rollback) before undoing a change.

Windows discovery and ping were exercised locally. Installation and service changes require a disposable lab test.

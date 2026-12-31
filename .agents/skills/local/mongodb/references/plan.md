# MongoDB development setup

## Debian 13 amd64

1. Verify hostname, VM AVX support, systemd, sudo and the [MongoDB platform matrix](https://www.mongodb.com/docs/community-platform-support/).
   Debian 13 uses the 9.x series. Never substitute a Debian 12 source.
2. Choose H. Review existing listeners, service state, configuration and backup.
   Confirm that port 27017 is for loopback development only. Avoid shared or production hosts.
3. Choose M. For a fresh install review the [vendor installation instructions](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-debian/).
   APPLY permits installation of the repository key and source and refreshes APT.
   Review the simulation before INSTALL. Package scripts may change service startup.
4. Check `systemctl status mongod`, `systemctl is-enabled mongod`, `ss -ltn` and the H ping.
   On failure inspect service logs locally. Reconcile pending work before retrying.
5. With approval stop only the newly started service. Preserve all database files.
   Review an APT removal simulation for newly added packages only. Restore prior service
   settings and remove only the source and key added by this run if no longer referenced.
   Verify APT and the original listener state. Package removal cannot undo database writes.

Linux package operations were tested with mocks. No live installation was performed.

## Windows development setup

1. Check the [vendor requirements](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-windows/) against the selected version. Check project compatibility and inspect custom installations outside PATH.
2. Review `sc.exe qc MongoDB`, service account, configuration, loopback binding, storage and backups. Stop if ownership or compatibility is unknown. A successful ping may belong to a standalone instance.
3. On a clean host review the WinGet package and publisher. Select the MongoDB service in the installer. Skip optional components unless needed. Start an existing service only after reviewing its data path.
4. Reopen the terminal to refresh PATH. Repeat M for the shell if needed. On failure inspect the service log locally, repair through the original installer and reconcile pending work before another attempt.
5. Confirm the ping with H. See [rollback](../SKILL.md#rollback) before undoing a change.

Windows discovery and ping were exercised locally. Installation and service changes require a disposable lab test.

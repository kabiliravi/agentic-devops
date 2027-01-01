# MongoDB Community Server

Run `./start.bat` on Windows or `sh start.sh` in Git Bash. Choose L locally or S for Linux SSH, then H for inventory.
On Debian 13 amd64, M checks the service, shell and port. On a clean host,
APPLY configures signed APT metadata and INSTALL approves the reviewed packages.
Use H again to verify the ping. Sudo can ask for its own password.
See the [setup plan](references/plan.md) and [recovery steps](SKILL.md#rollback).

- `MongoDB setup` - Review the detected host and proposed change. Cancel by leaving APPLY blank. Recheck pending changes before retrying.
- `Check host and prerequisites` - Inspect service, server version and loopback ping. Review the listener if verification fails.
- `Check versions on trusted PATH` - Check runtime versions. Correct PATH and retry.
- `Review plan` - Read prerequisites and rollback guidance. B returns.
- `Guided check` - Review the probe before running it. B cancels.
- `Run history` - Select a local report. Q closes the reader.
- `Latest run log` - View the most recent check. Q returns.

Use ? for context help, @ for optional assistance and X to return.

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.

Open **databases / mongodb**. On Windows, a passed ping with a stopped service can indicate a different MongoDB instance. Identify the listener before starting another service. Press Enter after reading the setup result.

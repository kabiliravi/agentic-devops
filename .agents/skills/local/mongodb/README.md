# MongoDB Community Server

Run `./start.bat` on Windows or `sh start.sh` in Git Bash. Choose L then H.
See the [setup plan](references/plan.md) and [recovery steps](SKILL.md#rollback).

- `MongoDB setup` - Review the detected host and proposed change. Cancel by leaving APPLY blank. Recheck pending changes before retrying.
- `Check host and prerequisites` - Inspect service, server version and loopback ping. Review the listener if verification fails.
- `Check versions on trusted PATH` - Check runtime versions. Correct PATH and retry.
- `Review plan` - Read prerequisites and rollback guidance. B returns.
- `Guided check` - Review the probe before running it. B cancels.
- `Run history` - Select a local report. Q closes the reader.
- `Latest run log` - View the most recent check. Q returns.

Use ? for context help, @ for optional assistance and X to return.

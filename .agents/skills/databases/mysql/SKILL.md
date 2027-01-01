---
name: mysql
description: "Browse MySQL databases, run reviewed SQL batches, inspect metadata, back up and restore data, or set up a development server."
---

# MySQL

## When to use

Use for an authorized MySQL connection or a reviewed development installation.

Choose J for direct local browsing or select SSH for a remote client. Use O to open SQL and Ctrl+S for file actions and execution review.

## Prerequisites

Python 3.10+, a trusted PATH and MySQL Connector/Python 9.2+ for data access. Check mysqldump and mysql for backups.
Use verified TLS for remote database access. Check the [setup plan](references/plan.md).

## Inputs to gather

Review the client host, database endpoint, port, user, target environment and intended scope.
Ask for passwords only in the hidden terminal prompt.

## Steps

Run `python -B scripts/cli.py`. Follow the [walkthrough](README.md#walk-through-the-task).
B opens databases and tables and views. M opens server setup in the main menu.
Use read-only access first. Review every requested write and confirm the target before RUN.
Back up before restore or destructive changes. Do not send data or credentials to AI.

## Verification

Check the service, database list, metadata and a known record. Review I for history.
Verify backups using an isolated test restore and compare indexes and record counts.

## Rollback

Cancel before execution or restore a tested backup after reviewing partial changes.
Preserve existing server data and volumes. K manages local sign-in and expiration.

## Safety notes

Use structured filters for untrusted input. The command editor can modify or delete data.
Require explicit approval for destructive changes. Check permissions, current costs,
network isolation and backup coverage. Keep production changes outside the setup wizard.

## Authentication and access

Choose **C** on the first screen for local connection strings or **K** on the selected
machine. **N** starts a new connection. After signing in, press **U** in the database
or object list for users, passwords, roles, memberships and privilege changes.
Check the target, keep a recovery administrator and inspect grants after each change.
Passwords are entered at hidden prompts. Rotate any saved login after password changes.

On a native server choose **M**, then **A** to launch mysql_secure_installation.
Review the utility prompts individually. Use provider controls for managed instances.
Specify the host for each account and role. Grant or revoke privileges on global, database,
table, column or routine scopes, assign roles, set default roles and inspect grants.
Use the SQL editor for vendor-specific privileges. In a table grid **J** saves or loads
filter presets and exports all matching rows as JSON. Imports accept up to 32 MiB of
scalar rows with writable columns. Matching primary keys update supplied fields.
Other rows insert. Supply every composite key field or omit the entire key for generated
IDs. Use transactional tables and back up first. Dates and decimals export as strings.

## Listener and port

On the native Linux systemd server select **M** then **L**. Review the configured
IPv4 addresses, TCP port, service state and listening sockets. Use **M** then **S**
for service controls. A confirmed edit makes a timestamped configuration backup,
starts or restarts the service and verifies its listening sockets against the service PID.
If verification fails, review the service journal and restore the reported backup
after checking it. Use **K** then **E** to update saved client settings.
Keep loopback for SSH browsing. Before adding a network address, configure access
control, verified TLS and firewall restrictions. Use 0.0.0.0 alone only when
all IPv4 interfaces are intended. Prefer a specific private address or loopback.
MySQL uses the mysqld section of a standard native configuration. This changes classic TCP, leaving the X Protocol alone.

## Diagnose connection loss

From the MySQL menu choose **T** to read the classic MySQL greeting without
sending credentials. Error 2055 means the connection was lost. The browser
rechecks the endpoint once and reports TCP, greeting and TLS advertisement
separately from authentication. For remote connections T requests TLS
and verifies the certificate chain and hostname using system trust or a trusted
CA PEM. The test stops before login. A failed login uses the same CA setting
for its diagnostic. For an issuer error obtain the public CA from the server
administrator. For a name mismatch check the server certificate SAN.

For a VM-local service, choose **S** at target selection. On the server use
**T** with 127.0.0.1 and port 3306, then **B** with an authorized MySQL
account. For direct remote connections verify the server name and trusted CA.

To use a Windows browser with an SSH-only database, keep a local forward open
in a separate PowerShell window. Replace the SSH account and server below.

    ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:13306:127.0.0.1:3306 account@server

Use J with 127.0.0.1 and port 13306. Match the database TLS setting used on
the server loopback connection. Use the database account, not the SSH account.
Stop the tunnel with Ctrl+C when finished. Only use a saved forwarded connection
when the intended tunnel is active.

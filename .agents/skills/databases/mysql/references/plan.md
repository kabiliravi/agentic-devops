# MySQL setup and verification

## Development server targets

**M** opens the setup menu. Check the machine, active service, port 3306, existing
data and backup before proceeding. Use **N** for native installation locally or in
an SSH VM. Windows uses WinGet, macOS uses Homebrew, Linux uses configured package
repositories through APT, DNF or Zypper. Package availability depends on platform
and vendor support. Install only from verified repositories. Never substitute a
different database engine. Complete vendor initialization and configure authentication,
TLS and restricted listening addresses. **S** reviews a named service operation.

**D** uses the active Docker context and **O** uses Podman. Prepare an existing
protected root password file readable by the container. Check the printed command
and volume name before CREATE. The port is published on loopback. Verify readiness
with the database browser. Treat the root account as initialization access only.

**K** targets the displayed Kubernetes context and an existing namespace. Supply
a pre-provisioned Secret with a password key. Restrict pod network access first.
PREVIEW runs a server dry run. CREATE provisions a headless Service and one
StatefulSet replica with a 10 GiB claim using the default storage class.
Check rollout status and use an authorized tunnel or port-forward for local access.
This configuration has no high availability and can incur storage charges.

## Recovery

Stop only services or containers created by this run. Inventory partial resources
before retrying a failed deployment. Back up the data and preserve named volumes
and claims. With explicit approval remove only the new workloads and service.
Verify original service settings and listener state. Package removal does not
undo writes. Restore a tested backup to an isolated target before replacing data.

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

# MySQL client and server setup

Open **databases / mysql** from the skills catalog or launch this directory with
`./start.bat` on Windows or `sh start.sh` on Linux or macOS. Choose **J** first to browse directly from this machine using a reachable database endpoint or published container port. Select L for local setup and settings or use
a trusted SSH target. The client, saved profile and backup directory belong to the
selected machine. Its loopback address points to that machine.

## Client files

Press **O** in the database or table list to open a trusted UTF-8 SQL file up to 100,000 bytes.
In the editor press **Ctrl+S**, then **S** to save a new file or **L** to replace the buffer
from disk. Review the batch before typing RUN. Opening or saving alone executes nothing.

Choose an existing absolute private directory on the client. The last 12 directories are
available for reuse or choose a different folder. Files are plaintext and never overwritten.

## Walk through the task

1. Choose **D** to check MySQL Connector/Python 9.2+. B also offers installation when the driver is missing. Tab fills INSTALL and Enter confirms each reviewed step. If pip is missing, the launcher offers a temporary installer environment when ensurepip is available, or a system python3-pip install on supported Linux targets. Review any sudo or package-manager prompt. The driver downloads into a private user directory. B continues to sign-in after verification. Use Python 3.10+, a trusted package index and compatible wheels.
2. Choose **B** and enter the database host, port (default 3306), user and hidden password. For MongoDB also supply the authentication database. Remote connections require TLS and default to certificate and hostname verification. Specify a trusted CA file when necessary.
3. After successful authentication choose Y to allow encrypted auto-login. The last valid host and port are remembered even if login fails. Enter a database username, separate from SSH. J or B opens the connection explorer after a successful login. Enter reconnects, N adds a server, E edits a copy, D forgets a profile and / searches. The grid hides usernames and passwords. Encrypted login stores the username and password together in the OS vault. Enter defaults to one month. Y chooses a year, C opens the calendar, or type YYYY-MM-DD. **K** opens the same explorer. Expired logins require both fields again.
4. Select a database, then one of its tables and views. Press Enter to view rows. **M** inside the browser shows metadata. **B** goes up. **?** lists shortcuts.
5. Use **A** for administration templates or **E** for an editable command batch. Check your account and destination. Use a read-only account for exploration.
6. Use **K** in the browser to back up. Verify a restore with **T** on an isolated test server before making destructive changes. Check **I** for history or **L** for the latest receipt.

## Grid and filters

| Key | Action |
| --- | --- |
| Up / Down, PgUp / PgDn | Select a row or load the previous or next page |
| Left / Right, Enter | Move across columns or inspect one full record |
| / | Find a partial name in a list, or a literal substring across grid columns |
| F | Choose AND or OR and add one or more column conditions |
| S | Add a sort column and choose ASC or DESC |
| C / R | Clear filters and sorting, or refresh |
| E / M | Edit a batch or inspect metadata |

For example, add `status = open` AND `score >= #10` with the field picker.
Use # for a number, true or false for booleans and unprefixed text for strings.
Choose contains for a literal substring. MongoDB substring search matches strings.
Structured filters accept scalar values and fixed operators. MySQL uses prepared
statements and quoted metadata identifiers. MongoDB uses typed filters and escaped
literal patterns. Use unique sort keys for stable pagination while data is changing.

## Command editor

Use native SQL. The connector handles semicolons in strings. SQL batches use a separate connection with autocommit enabled. Use explicit transactions where supported. A failed statement can leave earlier changes committed. Use the metadata grid for column definitions and Administration for indexes and schema.

```
SELECT DATABASE();
SELECT CURRENT_TIMESTAMP;
```

Use the shared syntax-colored editor with F10, undo, search and replacement.
**Ctrl+S** finishes editing. **RUN** explicitly executes the reviewed batch.
Blank returns to editing. **Ctrl+X** leaves. Only execute trusted commands.
The editor has the privileges of the database account. Never paste secrets or
concatenate untrusted input into a batch. Server audit logs may retain statements.

## Backups and recovery

Install mysqldump and mysql on the client host. Select a private backup directory
and an environment such as qa. A successful backup produces a name using client local time and epoch milliseconds.
The filename follows db-env-host-yyyyMMddHHmmss-epochMillis.sql. Use a filesystem supporting hard links.
No existing backup is replaced. Protect backups with encrypted storage.
The tools receive the password in a temporary, access-restricted option file.
The file is removed on normal exit. Protect the target's temporary storage.

Restore only a trusted backup to its intended database on a verified target.
SQL files can execute arbitrary statements. MongoDB restores matching namespaces
without dropping existing collections. Failed imports can leave partial writes.
Compare records, indexes, application checks and backup integrity before cutover.

## Setup and help

- `Connect and browse databases` - B connects on this machine. Use K to correct a saved host or login.
- `Connection settings` - Edit the last profile or type FORGET to remove its local password.
- `Check or install client driver` - D checks the Python adapter. It does not install the server.
- `MySQL setup` - M opens the native, container, Kubernetes and service actions. Read the [plan](references/plan.md) first.
- `Check host and prerequisites` - H shows host and tool discovery. Confirm versions and active listeners.
- `Check versions on trusted PATH` - C reads versions from supported tools.
- `Review plan` - P explains setup, verification and rollback.
- `Guided check` - G offers a reviewed prerequisite check.
- `Run history` - I lists result receipts. No commands, passwords or records are saved in these receipts.
- `Latest run log` - L opens the most recent receipt. Q closes the reader.

Use **@** for optional assistance. Share only sanitized descriptions. See [skill instructions](SKILL.md).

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
separately from authentication. For remote connections T asks for the SSL mode and by default verifies the certificate chain and hostname using system trust or a trusted
CA PEM. The test stops before login. A failed login uses the same CA setting
for its diagnostic. For an issuer error obtain the public CA from the server
administrator. For a name mismatch check the server certificate SAN.

## MySQL or MariaDB

Open **databases / mysql**, then **J** for a direct connection. If the explorer
appears, press **N** for new or **E** to copy and change a profile. At Server
type, press **M** for MySQL or **A** for MariaDB. **D** in the skill menu
offers the same driver choice. Confirm INSTALL if the driver is missing.
Saved connections remember the server type and use separate login storage.
Older profiles remain MySQL. The explorer displays mariadb:// for MariaDB.

MariaDB uses MariaDB Connector/Python 1.1.12+ (1.x). Automatic installation
requires a compatible wheel. Use **V** for verified TLS or **R** for encryption
without identity checks. CA-only mode is specific to MySQL. Selecting MariaDB
does not resolve certificate trust errors. For backup and restore install
mariadb-dump and mariadb on the client PATH. The data grid and SQL editor
are shared. Server installation and guided account administration target
MySQL. Use MariaDB SQL in the editor for version-specific administration.

## Direct MySQL and managed services

Choose **J** on the first menu. Use **N** if the connection explorer appears.
Enter the provider database DNS endpoint, classic MySQL port and database username.
For a publicly trusted certificate leave the CA field blank. For private trust
enter the absolute path of the provider's public CA bundle in PEM format or
choose its folder to browse certificate files. Never supply a private key.

Choose the SSL mode after entering your username. **T** also tests these modes without a password.

- **Enter / V** selects VERIFY_IDENTITY (recommended). Checks the chain and hostname.
- **C** selects VERIFY_CA. Checks the chain only. A different host with a trusted certificate could impersonate the server.
- **R** selects REQUIRED. Requires encryption and skips certificate and hostname checks. No CA file is needed. An impostor could steal credentials and data. Only use on a trusted network if you accept this risk.

Confirm either weaker mode with **Y**. Remote connections never retry in plaintext.
The explorer shows the saved mode. Reconnect, backup and restore use that mode.

The wizard tests TLS before requesting a password. On failure use **M** to change mode,
**C** to select another CA, **H** to correct the endpoint or **R** to retry.
A name mismatch requires a DNS name covered by the certificate or a corrected
server certificate. Contact the provider if the chain is incomplete. Once TLS
passes, use an account permitted from the client address. Successful connections
are available in the explorer. **E** edits a copy of a saved connection.

## Edit data and build queries

Open a table with Enter. **I** adds a draft row above the grid. **U** edits
the highlighted record. **Enter** opens JSON detail with fixed field names.
**V** switches views without losing changes. Use arrows or Tab to move,
**Enter** to edit a value, **Ctrl+U** to clear text, then Enter or Tab to accept.
Password fields are masked. Enter a replacement or Esc to keep the old value.

- **Z / Y** undo and redo accepted edits. **R** restores the selected field to
  its original loaded value. **N** sets null where permitted.
- **S** or **Ctrl+S** reviews the draft. **Y** writes one record. Enter returns
  to editing. **Esc** exits a picker or cell first, then cancels the draft.
- **Space** toggles a checkbox. **+ / -** step numbers. Up and Down also
  step a number while typing. **C** opens a picker for recognized temporal
  fields. Move by day or week with arrows and by month with PgUp/PgDn.
  Enter accepts the day. In the clock choose a component with Left/Right,
  adjust with Up/Down and accept with Enter.
- **D** in the original grid reviews a deletion with separate confirmation.
  After saving, **R** reloads and **C** clears filters that may hide a new row.
  Undo history lasts only for the current draft.

Enter dates as YYYY-MM-DD, times as HH:MM:SS and datetimes as YYYY-MM-DD HH:MM:SS.
The tilde before an auto-increment value marks a MAX + 1 estimate. The database
assigns the actual key. UUID primary keys stored as CHAR(36), VARCHAR(36) or UUID
without a default get a generated draft. **G** regenerates an eligible ID.
**Enter** on a reference searches as you type. Choose with arrows and Enter.
When there is no declared constraint, a unique matching primary key in another
table can suggest a lookup for an _id column. Verify the suggested table.
**F2** types a value directly. Updates and deletes require the primary key,
check original values and use bound parameters. Omitted insert columns use
defaults. Use the SQL editor for expressions.

### Query builder and AI assistant

- From a grid press **G** for the builder or **A** for AI. From the object
  list use **G** or **H**. The builder starts with the grid filters and sort.
  Select columns with Enter, press **B** to finish selecting, combine
  conditions with AND or OR, add search and sort fields, and choose a limit
  (default 100). Press **G** to open the draft in the editor.
- For AI, describe the result you need across the selected database.
  The preview includes every visible table and view in the selected database,
  column names and types, nullability, index keys and foreign key pairs.
  Describe joins in plain language, even when only one table is highlighted.
  Review the request and metadata before approving transmission. The client
  excludes row and document values, saved credentials and existing editor text.
  Keep secrets out of your request. A clarification leaves your draft unchanged.
  Review generated code and press **Y** to place it in the editor.
- In **E** press **Ctrl+S** then **G** or **A** to create a draft. **P**
  switches back to the previous draft when available. **Ctrl+X** exits.
  Inspect every statement before **Ctrl+S** then **RUN**. Editor commands
  run with your database privileges and may change multiple records.

## Reuse a database login

Choose **J** to connect from this machine. A remembered hostname alone means
the endpoint is known. It does not confirm a successful login. After a
successful sign-in choose **Y** to save both credentials, then Enter for one
month, **Y** for one year, **C** for the calendar or type YYYY-MM-DD.

Open **C** at target selection or **K** in the database menu. **Encrypted to**
shows the first day the login cannot be reused. Press Enter to reconnect.
**R** signs in again to replace or renew the login. **N** always creates a new
profile. **D** forgets the profile and its vault entry. A saved SSH login
is separate from a database login. A browser running over SSH uses the vault
on that host, independently of the local browser.

New profiles store connection settings and an opaque login reference.
Older username profiles migrate after successful reconnect. **Sign in** means
there is no encrypted login. **Disabled** indicates SKILL_NO_VAULT=1.
If encryption fails, review the error and check the OS user profile and vault
permissions. Neither credential is written to new plaintext profiles.

## Connection progress

Slow connections, page loads, queries, schema reads and native backup or
restore waits show a spinner in the terminal. Set SKILL_NO_SPINNER=1 to
disable it. Redirected output does not include animation.

## Backup directory

Press Enter to use ~/mysql-backups under the home directory of the user
running the client. On SSH this is the remote account. You can also enter
an absolute path or a path starting with ~/. The client creates missing
directories, checks write access and prompts again if the check fails.
Type - to cancel. Existing directory permissions stay unchanged.

## Troubleshoot with AI

Press **A** or **@** in a log opened through Z, Ctrl+G, I (run history) or L
(latest run). The assistant drafts an explanation and suggests checks and
verification steps. Review the log, attachments and request for sensitive
information before sending. Q returns from the viewer.

Database error screens with **A Ask AI** provide a troubleshooting draft
using the operation and available error code. Opening it does not retry
the operation or change permissions.

## Interactive grants

Select **U** on the skill main menu and choose a connection. **C** browses
the catalog, **G** checks your own grants and **M** opens account and role
management. Inside the database browser, **U** opens management directly.

Use arrows or Page Up and Page Down to move. Press **/** to search names,
scope and descriptions, **D** for details and **G** where shown for the
target's existing grants. Use **Space** to mark several items when checkboxes
appear. Enter accepts the marked set or the current row. B cancels.
Use **T** where offered to enter a name hidden by server permissions.
Review the command, press Q and explicitly confirm to apply it. Check
Inspect grants afterward. Catalog entries describe capabilities. The server
checks delegation rights and resource scope. Reference entries may vary by
server version or provider.

MySQL role names are accounts with a host. Accounts already used as roles
are labeled when membership metadata is visible. Confirm the grantee host
and review the selected role's grants. MariaDB roles use standalone names.
Privilege selections follow the chosen database, table, column, routine or
global scope. Set default roles separately if needed for login activation.

## Bulk access and administrator grants

Open **U > A** on the skill main menu. Choose Bulk roles / privileges,
Grant all roles, or Super admin / all privileges. Pick the user once.
For a bulk grant add roles and privileges at each required scope. You can
type a future database name without creating it. Server grants do not
require selecting an application database.

In checkbox grids, Space toggles a row, / filters, A selects every matching
row across pages and U clears all marks including hidden rows. D shows
details. Enter prepares the selection for review. B cancels. Read every
command and confirm the displayed target. A batch can partially succeed.
Inspect current grants before retrying a failed batch.

Choose GLOBAL for server privileges. Grant all roles uses confirmed visible
role memberships on MySQL and role accounts on MariaDB. Use T in the role
picker to supply an unlisted role. Role activation is separate from membership.
Super admin grants ALL PRIVILEGES ON *.* WITH GRANT OPTION. Proxy privileges
and later dynamic privileges can require separate grants. Confirm the host
as well as the username before approving a server-wide change.

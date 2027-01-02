# MongoDB client and server setup

Open **databases / mongodb** from the skills catalog or launch this directory with
`./start.bat` on Windows or `sh start.sh` on Linux or macOS. Choose **J** first to browse directly from this machine using a reachable database endpoint or published container port. Select L for local setup and settings or use
a trusted SSH target. The client, saved profile and backup directory belong to the
selected machine. Its loopback address points to that machine.

## Client files

In a collection grid press **J** to save or reload a JSON filter including search and sort,
export all matching documents across pages in canonical Extended JSON, or import a document
or array up to 32 MiB. Import ignores grid filters. Matching scalar `_id` values update
supplied top-level fields, including replacement of nested values. Missing IDs insert new
documents, so replaying a file can duplicate them. Review the collection and back up first.
Writes can partially succeed. For managed clusters enter `mongodb+srv://cluster.example.com`
without a password, port or URI options. DNS supplies the ports.

Choose an existing absolute private directory on the client. The last 12 directories are
available for reuse or choose a different folder. Files are plaintext and never overwritten.

## Walk through the task

1. Choose **D** to check PyMongo 4.8+. B also offers installation when the driver is missing. Tab fills INSTALL and Enter confirms each reviewed step. If pip is missing, the launcher offers a temporary installer environment when ensurepip is available, or a system python3-pip install on supported Linux targets. Review any sudo or package-manager prompt. The driver downloads into a private user directory. B continues to sign-in after verification. Use Python 3.10+, a trusted package index and compatible wheels.
2. Choose **B** and enter the database host, port (default 27017), user and hidden password. For MongoDB also supply the authentication database. Direct remote connections default to verified TLS. Specify a trusted CA file when necessary.
3. After successful authentication choose Y to allow encrypted auto-login. The last valid host and port are remembered even if login fails. Enter a database username, separate from SSH. Only for MongoDB already configured without authentication on loopback, type /local at the username prompt. This checks database listing access without credentials. J or B opens the connection explorer after a successful login. Enter reconnects, N adds a server, E edits a copy, D forgets a profile and / searches. The grid hides usernames and passwords. Encrypted login stores the username and password together in the OS vault. Enter defaults to one month. Y chooses a year, C opens the calendar, or type YYYY-MM-DD. **K** opens the same explorer. Expired logins require both fields again.
4. Select a database, then one of its collections. Press Enter to view rows. **M** inside the browser shows metadata. **B** goes up. **?** lists shortcuts.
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

Use MongoDB command documents in JSON or Extended JSON. Separate documents with semicolons. Shell JavaScript and relational SQL are unsupported. The filter picker samples top-level field names from the first 50 documents. Metadata shows sampled fields and indexes. For nested fields use the editor. Use administrative commands from the server view for admin scope.

```
{"ping":1};
{"listCollections":1};
```

Use the shared syntax-colored editor with F10, undo, search and replacement.
**Ctrl+S** finishes editing. **RUN** explicitly executes the reviewed batch.
Blank returns to editing. **Ctrl+X** leaves. Only execute trusted commands.
The editor has the privileges of the database account. Never paste secrets or
concatenate untrusted input into a batch. Server audit logs may retain statements.

## Backups and recovery

Install mongodump and mongorestore on the client host. Select a private backup directory
and an environment such as qa. A successful backup produces a name using client local time and epoch milliseconds.
The folder follows db-env-host-yyyyMMddHHmmss-epochMillis and contains db.archive.gz. Use a filesystem supporting hard links.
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
- `MongoDB setup` - M opens the native, container, Kubernetes and service actions. Read the [plan](references/plan.md) first.
- `Check host and prerequisites` - H shows host and tool discovery. Confirm versions and active listeners.
- `Check versions on trusted PATH` - C reads versions from supported tools.
- `Review plan` - P explains setup, verification and rollback.
- `Guided check` - G offers a reviewed prerequisite check.
- `Run history` - I lists result receipts. No commands, passwords or records are saved in these receipts.
- `Latest run log` - L opens the most recent receipt. Q closes the reader.

Use **@** for optional assistance. Share only sanitized descriptions. See [skill instructions](SKILL.md).

On Windows a stopped service alongside a passing ping can indicate a second server. Verify the listener before starting another instance. Debian 13 native setup uses a separate signed APT workflow.

## Authentication and access

Choose **C** on the first screen for local connection strings or **K** on the selected
machine. **N** starts a new connection. After signing in, press **U** in the database
or object list for users, passwords, roles, memberships and privilege changes.
Check the target, keep a recovery administrator and inspect grants after each change.
Passwords are entered at hidden prompts. Rotate any saved login after password changes.

For an existing standalone Linux mongod choose **M**, then **A** on the server.
The wizard checks the local systemd service, loopback binding, configured port and /etc/mongod.conf.
It creates the first userAdminAnyDatabase administrator or verifies an existing administrator.
After confirmation it saves a configuration backup, enables authorization, restarts mongod
and checks both login and denial of anonymous user listing. Schedule downtime, back up
data and prepare application credentials first. If verification fails, inspect the service
and backup before recovery. Restoring the original settings can disable authorization.
Use provider tools for managed clusters and platform-specific setup for other deployments.
MongoDB grants privileges through roles. Create a role, grant resource actions, then
assign it to a user or another role. Grant readWrite on the application database to a
separate application user when needed.

## Listener and port

On the native Linux systemd server press **S** for status. **Local TCP**
shows the listening address and port. 0.0.0.0 means all IPv4 interfaces.
Press **P** to change only the port (1-65535), **L** to change addresses
and port, **R** to refresh or **Q** to return. Enter keeps the current port.
Review the restart prompt. A restart disconnects clients. After verification
use **K** then **E** to update client profiles. Firewall rules are unchanged.

You can also select **M** then **L**. Review the configured
IPv4 addresses, TCP port, service state and listening sockets. Use **M** then **S**
for service controls. A confirmed edit makes a timestamped configuration backup,
starts or restarts the service and verifies its listening sockets against the service PID.
If verification fails, review the service journal and restore the reported backup
after checking it. Use **K** then **E** to update saved client settings.
Keep loopback for SSH browsing. Before adding a network address, configure access
control, verified TLS and firewall restrictions. Use 0.0.0.0 alone only when
all IPv4 interfaces are intended. Prefer a specific private address or loopback.
MongoDB uses /etc/mongod.conf. Enable authentication on loopback first.

**M then T** tests local ping and database listing without credentials and offers
to browse on success. **T** and **A** offer to start a stopped loopback service
before connecting. **L** offers the authorization wizard before network binding.
After enabling authorization, return to **L** to review any listener change.

## Server status and storage

On the selected Linux server press **S** at the MongoDB menu for the systemd
state, PID, TCP listener, loopback ping and configured data and log locations.
**M then S** controls the service. **M then T** tests local anonymous access.

For a native standalone WiredTiger deployment, verify an independent backup,
block clients and stop the service cleanly. Use **M then P** to change either
path in /etc/mongod.conf. Choose a new data directory and a new log filename
under trusted root-owned parent mounts, for example /mnt/db/mongo-data and
/mnt/logs/mongo-log/mongod.log. Enter keeps a current value. Verify persistent
mounts, disk capacity and OS access policies first. The wizard copies data
offline, compares file contents, keeps the originals and starts a fresh log on
next startup. An interrupted copy may leave a partial destination for review.
The service remains stopped. Start it with **M then S**, check **S**, and verify
records before allowing writes. For startup failure, inspect the journal and
restore the printed configuration backup while stopped. After new writes,
reconcile data before considering any rollback to the original directory.

## Login recovery and loopback TLS

Error 18 means MongoDB rejected the login. Retry with the actual MongoDB username
and the database where it was created. The name admin often identifies the
authentication database. M then T tests anonymous access. M then A can create a
first local administrator if permitted. An existing authorized administrator can
use U to reset a password. TLS does not change passwords.

For unconfigured loopback, Enter accepts No. Choose Y for an existing TLS server
and supply its trusted CA if needed. On a standalone Linux server listening only
on 127.0.0.1, M then E can generate a dedicated CA and a 365-day certificate
for localhost and 127.0.0.1 with OpenSSL. Review downtime before confirming.
The wizard backs up /etc/mongod.conf, requires TLS, restarts and verifies ping.
Local skill connections detect this configuration. Other clients must trust
the printed ca.pem and enable TLS. Never share server.pem. The signing key
is discarded. Arrange replacement before expiry. Use a separate certificate
for other hostnames. If restart fails, inspect the service journal and the
printed backup before recovery.

## Permission troubleshooting

Press **I** in a database or collection list to see the authenticated account
and server-reported roles. Code 13 means an operation was denied. An account
with userAdminAnyDatabase may manage users without being able to read their
application data. Request read on the intended application database for a
reader account. The browser requests only authorized collection names.
A database may be empty or have no visible collections. Press **B** to return.

Enter or 1 chooses one month for encrypted login reuse. The browser confirms
the expiration date after the credential store succeeds.

## Create a database or collection

Press **N** in Databases. Enter a database name, then one or more
collection names separated by commas. MongoDB creates the database with the first
collection. Inside the database press **N** to add collections. The account needs
createCollection access. Partial creation can survive an error.

**E** edits JSON commands on the highlighted database or opened collection. Try
{"ping":1} first. **A** opens server, database or collection command templates for
review. Press Ctrl+S then type RUN to execute. Ctrl+X cancels. Use JSON objects,
not shell expressions. Only run trusted commands.

## Edit data and build queries

Open a collection with Enter. **I** adds a draft row above the grid. **U** edits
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

MongoDB generates _id. New documents use sampled field names as suggestions.
**F3** adds a field on insert. **F6** cycles the type for new or null fields.
BSON datetimes use YYYY-MM-DD HH:MM:SS in UTC. **L** lets you select a
collection and search IDs and common name fields to store a reference.
Use detail view for nested values. Only changed top-level fields are sent.
Updates and deletes check the original document against the stored version.

### Create an account from a template

Connect as an authorized account administrator. Press **W** at Databases or
Collections. Enter an absolute folder on the client, then select a .txt file
containing one db.createUser declaration with user, pwd and roles in that
order. Choose the authentication database and verify the database for each
read or readWrite grant. Review the complete role list, especially grants
across all databases. Confirm with **Y** and enter a fresh password twice.
The importer ignores password lines and other commands including dropUser.
It never executes scripts or replaces an account. Use **U** at Databases to
inspect existing accounts and adjust roles. Test the new login separately.

### Query builder and AI assistant

- From a grid press **G** for the builder or **A** for AI. From the object
  list use **G** or **H**. The builder starts with the grid filters and sort.
  Select columns with Enter, press **B** to finish selecting, combine
  conditions with AND or OR, add search and sort fields, and choose a limit
  (default 100). Press **G** to open the draft in the editor.
- For AI, describe the result you need across the selected database.
  The client reads up to 50 documents per visible collection locally to infer
  nested field paths and types. The preview includes these paths, types and
  index fields. Restricted collections or rare fields can be missing.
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

### Troubleshoot a direct connection

Press **T** at target selection to test from this computer. Enter the database
hostname, TCP port and optional trusted public CA PEM. The test needs no
username or password. For SRV it identifies one seed before the cluster ping.

- DNS failures point to the hostname, DNS resolver or VPN.
- TCP refused or timed out means check the service, port, firewall and routing.
- Certificate errors distinguish name mismatch, issuer trust and validity.
  A certificate issued only for localhost cannot verify a remote DNS name.
- If TLS negotiation fails, the manual test can offer one unencrypted ping
  to that port. Enter declines. It sends no account credentials, but sends
  driver metadata. Login never downgrades automatically. Compare with **S**
  on the Linux server and review the TLS setting and server log.
- A successful ping does not verify login, database permissions or all replica
  set hosts. Check your authentication database and member DNS separately.

Remote connection failures also trigger a separate check without credentials.
No saved connection, firewall rule or server setting changes during testing.

For a direct remote hostname with TLS enabled, the browser verifies TLS before asking for
a database password. If the peer closes the handshake, compare **S** on
the server with **T** on the client. A plain ping alone does not verify TLS.
**L** in the main menu shows the latest diagnostic stages, including whether
authentication was skipped. Diagnostics log fixed status codes only.

### Direct MongoDB without TLS

Choose **J** and **N** for a new profile if the explorer opens. Enter the host,
port, database username and authentication database. At **MongoDB connection**
choose **N** for **No TLS** and confirm **Y**. The client skips certificate
questions and remembers the mode after successful login. The explorer marks
these profiles **NO TLS**. Use **E** to create a copy with a different mode.

Use only over a trusted private network or protected VPN. Traffic may be
read or modified en route. Encrypting credentials on disk does not protect
the network connection. Enter keeps verified TLS. SRV profiles require TLS.

## Grant application data access

The first administrator created by the setup wizard manages users. Connect on
the Linux server using B, 127.0.0.1 and authentication database admin. Press
**I** in Databases to inspect current roles. **P** checks the signed-in user
administrator and offers an additional data role. **D** grants readWrite on
one named application database, including a new database. **A** grants
readWriteAnyDatabase across application databases. Review the scope before
confirming. Existing roles remain assigned. Reconnect Compass and refresh.
The database appears after you create its first collection. Use **U** then
Revoke role to remove the grant from the account in admin.

## Back up before changing MongoDB

Press **F** in the database list or **M > F** on a native server while MongoDB
is running. Use **M > G** to check or install mongodump and
mongorestore on that client. Backups and restores also check their required
tool automatically. Review the package command and type INSTALL to proceed.
On Debian, review the APT preview. UPDATE refreshes configured indexes if
needed. Linux uses existing APT or DNF repositories, Windows uses WinGet
and macOS uses Homebrew. After verification the pending operation resumes.
Canceling or failing installation stops the pending change. The installer
does not configure repositories or grant database privileges. Pause writers,
choose a protected absolute directory outside the data directory and enter
the environment. Use an account with the backup role on admin. A user with
only userAdminAnyDatabase can use **U > Grant role** to assign backup on
admin to a dedicated existing account. Backup credentials are prompted
separately when starting from a change.

Type BACKUP to run one compressed mongodump. Each all-databases set holds
folders named <db-name>-<env>-<host>-yyyyMMddHHmmss-<epochMillis>, each
containing its native database directory. Protect the admin dump like a
secret. The logical dump excludes local and does not guarantee a single
point in time under concurrent writes. Test a restore on an isolated server
with mongorestore --gzip pointing to the timestamped database folder.
Use T then A for a single database archive created with K.

Creating databases, granting access and editing individual records skip the backup prompt.
For risky changes such as bulk imports, Y starts the guided backup.
N or Enter continues without a backup. A failed or cancelled backup
stops the pending operation. Storage relocation requires a verified backup
before stopping the original service.

For an existing administrator on the installed server, choose **M > A**,
decline first-user creation and accept local sign-in. This opens the same
grant flow as **B > P** without restarting, replacing accounts or changing
authorization. Choose D and the database name for scoped access. Reconnect
and use N to create the first collection.

## Backup directory

Press Enter to use ~/mongodb-backups under the home directory of the user
running the client. On SSH this is the remote account. You can also enter
an absolute path or a path starting with ~/. The client creates missing
directories, checks write access and prompts again if the check fails.
Type - to cancel. Existing directory permissions stay unchanged.

## Restore a JSON database folder

Press **T > F** in the MongoDB database list, even if the list is empty.
Choose the timestamped database directory on the machine running the client.
Each subdirectory names a collection and contains Extended JSON files
(one document or an array per file, with a unique scalar _id per document).
Use up to 32 MiB per file and 128 MiB total. Confirm the suggested database
name or enter a new one. Use NEW followed by the name for a fresh database.

Pause writers first. For existing databases, M merges by _id, updating
supplied top-level fields and preserving other fields and unrelated records.
R replaces the entire database, removing all collections, views, validators
and custom indexes. JSON folders recreate only the named collections and
documents. Replacement needs permission to drop the database.

Both choices require a fresh mongodump archive. Enter accepts the suggested
~/mongodb-backups directory. Choose the environment and confirm BACKUP.
The client checks gzip integrity. Test the archive on an isolated server
before confirming MERGE or DROP followed by the exact destination name.
Restore is not atomic. Keep the archive for recovery if a write fails.

## Troubleshoot with AI

Press **A** or **@** in a log opened through Z, Ctrl+G, I (run history) or L
(latest run). The assistant drafts an explanation and suggests checks and
verification steps. Review the log, attachments and request for sensitive
information before sending. Q returns from the viewer.

Database error screens with **A Ask AI** provide a troubleshooting draft
using the operation and available error code. Opening it does not retry
the operation or change permissions.

For error 13 during restore, check the named operation and destination.
If listCollections failed, no restore writes started. Use I in the database
browser to check roles. Ask an authorized administrator for readWrite on
the destination for a standard JSON import. Replacement also requires
dropDatabase. Check for partial writes if an insert or update failed.

## Standalone MongoDB access management

Select the machine running the client, then **U** in the MongoDB main menu.
Choose a saved connection or enter a new one. No database browser is needed.
**I** shows the authenticated identity. **R** checks listCollections on the
destination and offers a scoped readWrite grant to the signed-in user
administrator. Confirm the destination and type GRANT to add the role.
The wizard preserves other roles and checks the saved grant and listing.
Replacement requires a separate dropDatabase privilege.

Use **M** inside access management for other users, custom roles, inherited
roles and privileges. For a separate administrator use Grant role, the
database that owns the account, the target username, readWrite and the
destination database. Use Revoke role to undo a temporary grant.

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

For a JSON restore, choose Grant role, User, the database where the user
authenticates, then the username. For the role database select the restore
destination or type a new name with T. Choose readWrite for normal creation
and merge. dropDatabase is a separate privilege for replacement. Choose
admin as the role database for server roles such as backup. To build a
group, create a custom role, grant it actions or inherited roles, then
assign it to users. Built-in roles cannot be edited.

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

The authentication database identifies the user. A destination database
controls where a role such as readWrite applies. Pick Server roles for
admin roles such as backup. Cluster actions need no destination. Individual
privileges are grouped into a new custom role in admin. Grant all roles
uses the chosen role database and excludes the internal __system role.
Super admin adds root on admin while preserving other roles. For a JSON
restore prefer readWrite on just the destination. U > R checks this access.

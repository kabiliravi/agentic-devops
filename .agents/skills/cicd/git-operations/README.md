# Git operations and GitHub Actions

From the skill folder run `.\start.bat` in PowerShell or
`python -B scripts/cli.py`. Choose **L** for this computer. For a trusted remote
machine use **S** for Linux, **W** for Windows, or **K** and **V** for explicit
SSH keys. Check the host fingerprint and confirm the detected hostname.
The selected machine owns the checkout, history, Git credentials and GitHub CLI session.

## Start the skills catalog

In PowerShell, run these commands from the repository root.

```powershell
# Open the full skills catalog (also available with -Catalog)
.\start.bat

# Optional shortcut to Git on this computer
.\start.bat -Git

# Choose a local or SSH target for Git
.\start.bat -SelectTarget
```

PowerShell reserves `start` for Start-Process. Include the relative path and
extension. Where script execution is permitted, `.\start.ps1` accepts the same switches.

Choose **1 GitHub**, **2 GitLab**, **3 Bitbucket** or **4 Other Git server**
for a custom host. Then choose the next step.

| Key | Task |
|---|---|
| C | Paste a clone URL and choose a local workspace. Review the destination before APPLY. |
| L | Choose a local checkout from the grid. E enters a new path or adds a missing origin. |
| H | Reopen a saved checkout or URL for this provider. |
| K | Sign-in, token setup, SSH keys and troubleshooting |
| W | Browse a cloud workspace, repository and files, or clone from the picker. |
| O | Open a remote URL without a checkout. |
| B | Change provider. |

**Repository grid** ? Choose L before choosing a provider for all local clones, or H to include saved URLs.
After choosing a provider, H filters history and L shows local checkouts only.
The first visit from a local skills checkout imports immediate sibling checkouts with a valid origin.
History lives in `~/.local/state/skill-cli/git-operations/defaults.json` on the selected machine.
Use arrows and Enter to open a row and I for full paths.
P changes provider (1 GitHub, 2 GitLab, 3 Bitbucket, 4 Other, blank for all) or accepts part of a name.
L filters the local path, U the remote URL, and / any column. Partial matches ignore case.
Filters combine. Blank clears one filter and F resets all filters while keeping the checkout or history view.
A imports a parent folder and R searches nested folders up to each checkout. Confirm with IMPORT.
D then REMOVE forgets one row. C then CLEAR forgets all providers, even in a filtered view.
Both leave checkouts, remotes and credentials intact.

### Edit working files and commit a selection

After selecting a checkout, choose **W Working folder**. This view includes tracked and
untracked files except ignored untracked paths. Enter opens a folder or a read-only preview.
Git status columns show index and worktree changes. M means modified, A added,
D deleted and ?? untracked. A star marks a folder with changes. Use C for changes only,
/ to find a path and Space to mark files across folders. B goes up and X exits. Q exits when no operation is pending.

The XY columns show the index on the left and working tree on the right. A mark [x]
only selects a path. Del or F10 > File > Delete files previews all marked files
across folders, or the highlighted file when nothing is marked. Y permanently
deletes working copies, including untracked files and local edits. Enter cancels.
Use S to stage tracked deletions. After staging a new file, ?? becomes A in the index column.
Modified (local) is the filesystem timestamp on the selected host. Last Git author
is the author of the latest commit touching the path. File owner is the filesystem
account, shown on wider terminals. Neither identifies the editor of uncommitted
changes. A dash means information is unavailable.

If an earlier operation is pending, press Q or F10 > Git > Review pending. Writes
also open review automatically. Check the recorded operation and type REVIEWED
only after checking its outcome. This clears the marker without repeating the
earlier command. Confirm the new command separately with APPLY.

Press **N** to create a file in the current folder. Enter a filename and type directly
in the editor. Ctrl+S asks before creating the UTF-8 file, even when empty. Ctrl+X cancels before
saving. Existing files are never replaced by New file. Git shows new files as ??
until staged, unless ignored.

Press **E** on a working file to edit. Press Ctrl+S and confirm with Y then Enter.
The browser returns to the containing folder and highlights the saved file. Decline
to keep editing without writing. Use Ctrl+X to cancel, Ctrl+W to find, Ctrl+L for a line, Ctrl+Z to undo and Ctrl+R to redo.
F10 opens the menus for selection, cut, copy, paste, indentation, duplicate lines and
replace all. R from preview opens the separate search viewer with regex and case options.
J browses immutable local commits. W from a local snapshot opens its current working
copy for a fresh review. Remote snapshots stay read-only.

Use **S Stage**, **U Unstage** and **V Diff** in the browser or read-only working preview.
In the interactive browser, S, U, M, A, L and P keep the file list visible.
**Z** opens the latest Git run. **Ctrl+G** opens run history. Both are under F10 > Logs.
Logs record results, cancellation reasons and step exit codes without storing messages or patches.

**Space** checks a file. Press **M** to commit checked, fully staged files. The form
lists included files and skips unstaged or partially staged paths. Use S first if you
intend to stage all edits in the selection. A explicitly commits the entire index.

The boxed editor starts with the staged file list and lines added or removed.
Use PgUp/PgDn to inspect the list. Type in **Commit message** and use Tab to switch
to **Comment (optional)**. Ctrl+N inserts a new comment line. Ctrl+Z undoes the
last edit in the active field. Enter reviews the message. Press Y once to commit,
N or Esc to cancel. Blank messages stay open.

Press **F4** or type **/ai draft** and press Enter in either field for an editable
subject and summary. The assistant uses a filtered excerpt of the selected staged
changes (up to 12,000 characters), with separate space for file counts and patches.
Check the preview for sensitive data. Press **S** on that screen to send the reviewed
request to the displayed provider and generate a draft. E, Q or Esc returns without
sending. Tab switches fields in the returned draft. Enter reviews the commit and
Y approves it.
Cancelling AI keeps manual text. Review and edit the draft before committing.
In the browser, S and U use [y/N]. Press Y to proceed or Enter to cancel.
For inline prompts marked [Tab fills], Tab completes the required word and Enter submits it. Cancelling a commit leaves the staged files intact.
The browser keeps your marks and updates the status columns in place.
Preview shortcuts target only the open file. Browser shortcuts target marked paths first,
otherwise the highlighted file or changes under the highlighted folder. Space toggles a file or folder. Use **+ Check all** or **- Uncheck all** in either view,
also available under F10 > File. Check all replaces existing marks with the current folder
and its descendants. In a search it selects matching files across pages. In Changes it
selects all matching changes across the checkout, including collapsed folders. Uncheck
all clears every mark. Stage and commit skip clean files. Stage selected changes before
committing. Git ignores untracked paths excluded by ignore rules.

**C Changes** shows an indented tree with an XY status beside each file. Enter folds
or expands folders outside search. A partially marked folder has a [-] checkbox.
Search expands matching paths. F10 > Git includes branch tools.

| Key | Branch operation |
|---|---|
| F | Fetch origin without merging or pruning. |
| K | Preview commits incoming from the matching origin branch at the last fetch. |
| Y | Fast-forward only to that fetched commit. Requires a clean checkout and rejects divergence. |
| I | List local and remote-tracking branches. |

F10 > Git opens history, selective
commit, branch operations, remotes and local or remote snapshots. Use F10 > View for search or refresh.

In the working folder, **M** requires checked files. **F10 > Git > Commit all staged** (A)
uses the entire index regardless of marks. **T** shows branch and file status.
**L** pulls the current branch by fast-forward only and requires a clean checkout.
**P** previews outgoing commits and pushes the branch after approval. Both operate
on the whole branch. Return from a review or tool to refresh the same folder.

Press **G** in the browser or preview, or **Ctrl+G** in edit mode.
Save changes before using Git. Choose F for the current file, S to mark changes,
M for marked files or A for every change, including new files and deletions.
Review V diff or H history, then D stage and M commit for the same scope.
U unstages selected paths while keeping working files. Review the paths before confirming.
P pushes the branch and can publish earlier commits too. Confirm the branch, review
outgoing commits against the local tracking ref, and verify the remote SHA after pushing.

Full keyboard editing requires an interactive VT terminal. Syntax colors use lightweight
extension and filename rules. Editing supports regular UTF-8 or BOM-marked UTF-16
files up to 1 MiB with consistent line endings. Links, binary data, mixed line endings
and external changes are excluded from saving. Saving changes the local file immediately.

The repository menu shows the URL and checkout path. S reviews status, U pulls,
D stages, M commits, P pushes and E manages remotes. GitHub repositories also
offer A for Actions. Choose B to return. Each write still requires review.

## Browse workspaces and repositories

Choose a cloud provider then W to browse its workspaces. For the full workspace menu below, choose T then W at the Git Operations provider screen. All local paths refer to the selected machine.
To clone onto your Windows computer, choose **L** at the initial target selector.
A remote SSH target keeps its own workspace, Git login and saved history.

| W shortcut | Starting point | Example |
|---|---|---|
| 1 | GitHub user or organization | `https://github.com/kabiliravi` |
| 2 | GitLab.com group, nested group or user | `group/subgroup` or `@username` |
| 3 | Bitbucket Cloud workspace | `https://bitbucket.org/team` |
| U | Direct Git URL, existing checkout or new clone | `git@github.com:owner/project.git` |
| F | Temporary remote branch snapshot | HTTPS or SSH clone URL |
| L | Local workspace or repository | `F:\projects` |

### Cloud navigation

Choose P to open a public owner or group, M to list your workspaces after
login, or T to enter a named private workspace. Use the workspace home URL
or slug without credentials. Select a repository, then F to open its default
branch or supply a branch or tag. Select folders to descend and files to read.
B returns to the parent. The numbered picker supports N and P for additional
rows. Choose the next API page entry for more results from the provider.
Use Q or Esc to close the viewer. The viewer has search, scrolling and copy.
It has no edit, save or automatic AI upload. Files must be UTF-8 or BOM-marked
UTF-16 text up to 1 MiB. Avoid sharing clipboard contents from private files.

Cloud folder browsing uses read-only API requests without a checkout. For
private access use a token with read access to your identity, workspaces,
repositories and files. Bitbucket Cloud also asks for the Atlassian account
email. Save only on a trusted host when offered after login. API credentials
are scoped to one provider and kept separate from Git transport credentials.
See the [GitHub](https://docs.github.com/en/rest/git/trees),
[GitLab](https://docs.gitlab.com/api/repositories/) and
[Bitbucket](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-source/)
API guides for scope and pagination details.

Plain Git exposes refs and objects for a known repository URL. It has no
standard workspace directory API. For other servers use W then F with a
clone URL. FETCH downloads a shallow snapshot into a temporary bare Git
repository, which can be large. It is removed on normal exit. No checkout
or working files are created. The server must support shallow fetch.

### Reuse, clone and add remotes

1. For a checkout you already have, choose your provider then L and enter its absolute
   path. If origin is missing, enter the URL and confirm APPLY to add it.
   For local reading without a remote, use W then L then F.
2. From a cloud repository select C for HTTPS or S for SSH. Alternatively
   choose W then U and paste a clone URL. Enter an existing checkout or the
   parent workspace. The CLI checks the expected folder and registered
   renamed checkouts in that workspace. Supply an unregistered renamed checkout
   directly. A different origin stops the operation. Review the new destination
   before APPLY. No existing checkout is overwritten.
3. Choose E then A for a second named remote such as upstream. E then L
   displays fetch and push URLs. E then F browses a selected remote.
   Pull and push continue to target origin only. Adding a remote never pushes.
4. Choose your provider then H to reopen a saved entry. H within a cloud repository
   saves a URL only. Browsing a local workspace lists immediate Git children
   only when requested. This listing does not register them all.

### Script responsibilities

| Module | Responsibility |
|---|---|
| git_ops.py | Git commands, history, authentication and GitHub Actions |
| repo_browser.py | Shared navigation, checkout matching, remote management and text viewer |
| forge_providers.py | HTTPS requests and separate GitHub, GitLab and Bitbucket API adapters |

The provider-specific GitHub and Bitbucket skills remain available for their
publication, workflow, wiki and API tools. Git Operations is the common entry
point for repository browsing.

## Diagnose staging and verify Git writes

Select a local checkout and choose **Y**. The same checks are available from
PowerShell in the skill folder.

```powershell
# Inspect the selected checkout without changing its index
python -B .\scripts\git_check.py --repo "F:\projects\agentic-devops"

# Create a disposable repository, commit and verify a real local push
python -B .\scripts\git_check.py --local-test

# Optional live test against the selected origin, with explicit confirmation
python -B .\scripts\git_check.py --repo "F:\projects\agentic-devops" --remote-test
```

- `Diagnose Git and test stage, commit and push` - D inspects status, staged changes, locks, conflicts and identity. L tests an isolated local receiver. R offers a live test on a fresh clone of the remote default branch.
- `Stage path` - Press D in the repository menu, then Enter to pick one changed file. You can also enter a relative or absolute path inside the checkout. Review the dry run before APPLY.

The live test requires PUBLISH, can trigger CI and leaves a uniquely named
test branch for review. Check branch protection, permissions and costs first.
Only the generated test file is committed. Both tests compare the receiver
commit ID to the test commit after a push dry run and a real push. Neither
changes your original branch or index. A local pass cannot verify cloud access.
After review, remove only the test branch through the provider if authorized.

A failed stage releases its own marker only when the tracked index entries
are unchanged. Q still applies to an older or uncertain marker. Never remove
an index lock while another Git operation might own it. L shows the latest
receipt. Z includes exit codes and safe failure descriptions for AI review.
Raw Git errors, paths and secrets are excluded from these logs.

## Git results and pending changes

The repository heading shows the latest Git action and outcome. L opens its
receipt. I lists past runs on this machine and Z opens session events. A pull
receipt groups the initial status, pull and final status checks. Receipts show
the UTC time, exit codes and a short result without raw output or credentials.

A blocked pull did not run. Use Q to identify the earlier pending change.
Check the recorded checkout and remote before typing REVIEWED. Enter keeps
the marker. Clearing it does not retry or undo anything. Select U again to pull.
After an unverified result, inspect the actual state before retrying.

## Provider sign-in and troubleshooting

Choose GitHub, GitLab or Bitbucket, then **K** before cloning or after opening
a checkout. Start with **D** to inspect the tools, SSH agent and encryption
backend. **N** shows the official token creation page. Generate the token on
the provider site, set an expiry, copy it while visible and paste it only into
the hidden terminal prompt. Never send tokens to chat or include them in Git URLs.

| Provider | Token permissions and identity | SSH registration |
|---|---|---|
| [GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) | Fine-grained token for selected repositories. Contents read for clone and pull, write for push. Check organization approval and SSO. | [GitHub keys](https://github.com/settings/ssh/new) |
| [GitLab](https://docs.gitlab.com/user/profile/personal_access_tokens/) | Include read_user for identity checks. Choose read_repository or write_repository for Git and read_api for private group browsing. | [GitLab keys](https://gitlab.com/-/user_settings/ssh_keys) |
| [Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/) | Select Bitbucket scopes for user read and repository read, plus write for push and workspace read for discovery. Use the Atlassian email for the API. | [Bitbucket keys](https://bitbucket.org/account/settings/ssh-keys/) |

After the identity check, SAVE authorizes encrypted storage for this OS user,
this execution host and this provider. A replacement supersedes the prior
provider entry. The skill uses it for HTTPS Git and workspace browsing.
It does not change global Git configuration. Separate tools such as gh
and other API explorers can have independent logins.

On Windows the folder is `$HOME\.local\state\skill-cli-vault\git-providers`.
A user ACL and Windows DPAPI protect it. Linux requires a private user
directory and working systemd-creds --user support. Programs running as you
can access your credentials. Encryption failures stop saving. On Windows
check that your normal profile is loaded. Never work around a failure by
saving a token in a text file. F removes only this skill's local provider token.
Revoke a leaked or retired token at the provider as well.

### SSH recovery

- `Generate and register an SSH key` - G offers a dedicated Ed25519 key, prints its public part and opens registration instructions. Choose a passphrase. Register the public key yourself.
- `Load an existing key into ssh-agent` - A asks when to unload the key. Enter defaults to one month. Set a shorter date if appropriate. Supply the absolute private key path locally, never key contents. Check the agent with `ssh-add -l`. On Windows check `Get-Service ssh-agent` and ask an authorized administrator to start it if needed.
- `Test SSH identity and verify host fingerprint` - T opens the provider fingerprint reference. Compare the fingerprint before accepting. Stop on a mismatch. GitHub can return status 1 after a successful greeting.
- `Test current remote read access` - R runs ls-remote. Public reads can succeed without authentication. Read success does not establish push rights.
- `Test SSH repository access` - S tests the SSH equivalent of the selected URL. To retry a failed clone, choose C with the displayed SSH URL and a clean destination.
- `Switch origin to SSH after a successful read test` - M requires matching fetch and push URLs and a successful SSH read before APPLY. Review the rollback command and verify both URLs afterward. No write is retried automatically.

A DNS, proxy, TLS or network failure can occur before authentication. Check
connectivity before rotating tokens. For rejected pushes, review divergence,
protected branches and write permissions. Changing transport cannot override
server rules. Use Q to reconcile any interrupted operation before switching.
Agent forwarding stays disabled. For a remote execution host, set up credentials
on that host only if authorized.

GitHub Actions uses [GitHub CLI authentication](https://cli.github.com/manual/gh_auth_login)
independently. Check `gh auth status --hostname github.com`. Sign in with
`gh auth login --hostname github.com --web` on a trusted machine with a working
credential store. GitHub CLI can fall back to a plaintext file if secure storage
is unavailable. Check storage before login and use `gh auth logout` to sign out.
Workflow dispatch needs Actions write access and a workflow_dispatch trigger.
Review cost, deployments and input defaults before dispatch or retry.

## More Git tools (T on the Git Operations provider screen)

- `Browse workspaces or clone` - Open a provider, local workspace or clone URL. Review the destination before applying.
- `Manage Git remotes` - Inspect remote URLs, browse a snapshot or add a new named remote.
- `Browse local commits` - Inspect a local branch or tag without changing the worktree.
- `Browse remote snapshot` - Fetch a temporary branch snapshot after confirmation. B goes up one directory.

- `Select repository` - Register a URL or checkout, or reopen a saved pair. B cancels.
- `Git status` - Show the current branch and changed files. Recheck origin if blocked.
- `Clone` - Create a new checkout. Preserve any partial directory for inspection.
- `Pull fast-forward` - Update a clean branch from its matching origin branch. Resolve divergence manually.
- `Stage path` - Add one literal file or directory. Review the index before committing.
- `Commit staged changes` - Edit a subject and body. Ctrl+O accepts the editor, then APPLY commits.
- `Push branch` - Publish the selected commit to its matching branch and verify its SHA. No force push.
- `GitHub Actions` - List workflows or runs, inspect a run, dispatch with defaults, rerun failed jobs or cancel.
- `Credential setup` - Request secure storage or load an SSH key. Enter declines.
- `Review pending change` - Verify interrupted work independently. REVIEWED clears only the marker.
- `Check prerequisites` - Locate Git and gh. Only Git is needed for Git operations.
- `Tool versions` - Check executables on a trusted PATH.
- `Read guide` - Show this guide without modifying a checkout.
- `Guided check` - Review tool discovery before running it. B cancels.
- `Run history` - Open a local check receipt. Q closes the reader.
- `Latest run log` - Inspect the latest receipt. Q closes the reader.

## Assistant, logs and preferences

Press **?** for menu help, **@** for the optional AI assistant or **Z** for session
logs. Use **I** and **L** for operation receipts. In the reader, use A to review
an assistant draft and its sources. Review provider settings and any context
before sharing. Keep tokens, private logs and confidential code out of prompts.
Receipts contain operation identifiers and results. Git output stays in the terminal.
Use **R** to review a saved action. **F** at the action menu clears preferences,
including repository history in `~/.local/state/skill-cli/git-operations/defaults.json`.
Credentials remain in their respective stores. **X** returns to the caller.

See the [skill instructions](SKILL.md) and [recovery checklist](references/plan.md).

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.

### Working folder shortcuts

Select **..** inside a subfolder to move up. In the working folder or Changes view,
**Del** reviews the marked files or the highlighted file. Confirm only if you can
lose local edits. Use **S** to stage deletions. Marks and staging are independent.
**S** and **U** accept Y or default to No. Tab fills indicated confirmation words.
**M** commits marked fully staged files. Review whitespace locations before choosing
whether to keep them. **F4** drafts from the reviewed staged patch. **S** sends
the preview, then review the editable message and confirm the commit separately.

**D** opens sign-in from the file browser. **K** opens it from the repository menu.
**R** tests reading. **N** creates or replaces a provider token. Review SSH options
if HTTPS fails. Provider tokens use the encrypted vault. Without a saved provider
token, Windows can use the configured Git Credential Manager for supported cloud
remotes. **P** pushes the branch including outgoing commits. Verify the remote SHA.

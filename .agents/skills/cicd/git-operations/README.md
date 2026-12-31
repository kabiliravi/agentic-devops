# Git operations and GitHub Actions

From the skill folder run `.\start.bat` in PowerShell or
`python -B scripts/cli.py`. Choose **L** for this computer. For a trusted remote
machine use **S** for Linux, **W** for Windows, or **K** and **V** for explicit
SSH keys. Check the host fingerprint and confirm the detected hostname.
The selected machine owns the checkout, history, Git credentials and GitHub CLI session.

## Start with a Git provider

In PowerShell, run these commands from the repository root.

```powershell
# Open the provider menu on this computer
.\start.bat

# Choose this machine or a verified SSH host first
.\start.bat -SelectTarget

# Open the complete skills catalog
.\start.bat -Catalog
```

PowerShell reserves `start` for Start-Process. Include the relative path and
extension. Where script execution is permitted, `.\start.ps1` accepts the same switches.

Choose **1 GitHub**, **2 GitLab**, **3 Bitbucket** or **4 Other Git server**
for a custom host. Then choose the next step.

| Key | Task |
|---|---|
| C | Paste a clone URL and choose a local workspace. Review the destination before APPLY. |
| L | Open an already cloned checkout. Check its origin or review adding a missing origin. |
| H | Reopen a saved checkout or URL for this provider. |
| W | Browse a cloud workspace, repository and files, or clone from the picker. |
| O | Open a remote URL without a checkout. |
| B | Change provider. |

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

## Sign-in and recovery

Git authentication failures during clone, pull or push offer the same setup as K.
Decline with Enter. A connection failure, rejected push, missing repository or
permission issue can require a different fix. Review **Q** before retrying.
No command retries automatically. A partial clone may require a new directory.

For HTTPS, create an [expiring access token](https://github.com/settings/personal-access-tokens)
limited to the intended repository. Grant Contents read for clone and pull or
write for push. Updating workflow files can require additional permissions.
Choose SAVE only on a trusted machine. Enter your login and token in the hidden
prompt. The skill sends the token to [Git's credential helper](https://git-scm.com/docs/gitcredentials)
over standard input. It selects wincred on Windows, osxkeychain on macOS or
libsecret on Linux. Install the appropriate helper and unlock its keyring first.
The skill scopes credentials by repository path. Other Git clients can have
different helper settings. Remove the entry in the OS credential manager and
revoke the token at its provider when access ends.

For SSH, verify [GitHub host fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)
before enrolling the host. Start a trusted SSH agent and register the public key
with your Git host. Choose ADD to load an existing private key for one hour.
Use `ssh-add -d /path/to/key` to unload it early. SSH agent access is local
to the execution host. Agent forwarding is disabled. The git:// transport has
no authentication or encryption and is limited to explicitly trusted reads.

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

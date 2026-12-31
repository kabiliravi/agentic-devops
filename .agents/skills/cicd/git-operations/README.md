# Git operations and GitHub Actions

Start with `sh start.sh` in Git Bash, `.\start.bat` in Windows Command Prompt or
`python -B scripts/cli.py`. Choose **L** for this computer. For a trusted remote
machine use **S** for Linux, **W** for Windows, or **K** and **V** for explicit
SSH keys. Check the host fingerprint and confirm the detected hostname.
The selected machine owns the checkout, history, Git credentials and GitHub CLI session.

## First run

1. Press **N**, then **U** and enter a URL such as `https://github.com/owner/project.git`
   or `git@github.com:owner/project.git`. Never paste credentials into the URL.
   Choose **D** inside N to register an existing checkout by absolute path.
2. Choose **C** to clone into a new absolute directory. If you only need GitHub
   Actions, choose **A** directly after adding a GitHub URL.
3. Next time, use **N** then **H**. Select a row with arrows and Enter or its
   number. Use N and P to page through up to 100 recent URL and folder pairs.
   The current repository appears in the menu title.
4. Use **S** to review changes, **D** to stage each intended path, **M** to
   commit and **P** to push. Each write shows a commented Git Bash command and
   waits for APPLY. Confirm the remote SHA after publishing. Review the actual
   staged diff separately for sensitive material before committing.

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

## Menu reference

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

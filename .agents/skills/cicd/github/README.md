# Git repositories and provider tools

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

Run `sh start.sh` or `start.bat`. Choose the machine that holds your checkout.
Credentials entered over SSH belong to the selected machine. Use only trusted hosts.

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

## Catalog navigation

Open **git** in the main catalog. In the full checkout, T on the provider
screen opens additional Git operations and preferences. Choose Bitbucket
then T for repository access keys, Jenkins integration and the REST explorer.

## GitHub tools

Choose GitHub then T before or after opening a checkout. Use I for feedback
and 1 to return. For GitLab CI and API operations choose GitLab then T.

| Key | Operation |
|---|---|
| I | Feedback to issue wizard |
| A | Inspect Actions permissions, triggers and pinned references |
| B | Select a built-in project template and preview local files |
| O | Display saved Git Operations remote URLs and checkout paths for this user and host |
| U | Preview a new scaffold and create the repository with GitHub CLI after approval |
| N | Check GitHub owner and repository name with Bash and gh in a full checkout |
| W | [Wiki inventory and index checks](wiki-README.md), [setup and publishing scripts](wiki-SKILL.md) |
| E | Browse GitHub repositories, branches, pull requests, issues and workflow runs |
| P | Review the operating plan and recovery instructions |

- `Choose a built-in project template` - Pick a layout from ARCHETYPES in scripts/scaffold_repo.py, then enter the GitHub owner and new repository name. The proposed URL is illustrative. B performs no repository scan or remote creation.
- `Show saved Git Operations repositories` - Read the Git Operations history on this host. Entries include imported local checkouts and saved URLs. No remote lookup occurs. Choose the provider then H to reuse a saved location.

**W ? U** previews a wiki update from a clean matching checkout. Use a full local installation
with Bash, Git and GitHub CLI for publishing. Verify the Git or gh identity separately from the
API token. Review files and permissions, keep a recovery copy and confirm the exact destination.
Do not retry an interrupted publication until you check both destinations.

API browsing uses read-only requests. Use a least-privilege personal token at the hidden prompt.
Verify the signed-in identity and repository before acting. Each provider has a separate vault entry.
Use N/P for pages and Esc to return. Scaffolding and wiki publication have separate approval steps.

## Guided review and run history

At the action menu press **7** to review an action. Choose **H** for help,
**B** to back out or **C** to continue with the usual checks and approvals.
**8** lists recorded actions and **9** opens the latest. **Z** opens session logs.
A selection records intent. Verify the outcome before repeating a change.

In a full terminal, press **A** in the viewer to prepare an AI draft with the
path and evidence. Use **/sources** to add text files or public HTTPS sources.
Review the request with **Ctrl+O**, then **E** to edit or **S** to send.
**F8** copies loaded text and **F9** copies the path when available.
Scroll up during streaming, use **End** to follow again and **Esc** to review
cancellation. Check the displayed Markdown path under `~/.config/skill-cli/reports`
on the executing host. **Save As** creates another copy.

## Terminal coding assistant

[Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md).

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](../../common/README.md#terminal-coding-assistant).

## Feedback to issue wizard

Choose **L** on your own machine, then **I**. Work stays in memory until you approve publication. Returning to the parent menu discards the session draft. No Markdown file is required.

1. **F** collects reviewer, source, multiline feedback and title. Preserve the original wording and confirm permission to attribute it. **M** instead reads a local Markdown file with a first-line H1 or a ten-digit ID from the SDLC pack's issues directory.
2. **A** asks an AI provider to assess the problem, distinguish evidence from assumptions and suggest implementation, diagrams and acceptance tests. Review the exact outbound text, type SEND, edit the result and type APPLY. Captured feedback remains separate from the analysis. Imported Markdown is fully editable, including quotes.
3. **N** edits the title. **E** edits the body. Press **F4** for AI on a selection or the entire buffer. Describe the change, choose the provider and model, then confirm SEND. Close the suggestion with Q. R replaces, A appends, Enter discards. Ctrl+Z undoes, Ctrl+O accepts. In plain mode use /ai and finish with a single dot. Never include secrets. Provider charges may apply.
4. **D** changes the destination. Default is GitHub Issues at [kabiliravi/agentic-sdlc-skill-pack](https://github.com/kabiliravi/agentic-sdlc-skill-pack/issues). **P** previews. **C** checks the destination and shows the final review. Only CREATE sends a write. GitHub Actions is separate from the Issues API.
5. Check the returned link or ID. GitHub checks open and closed titles across pages, skips exact matches and verifies the posted body. Other services verify the title after creation. Inspect existing items yourself on these services. After a timeout inspect the remote tracker before typing CHECKED. Never retry blindly. Correct or close an erroneous item in its tracker.

### Tracker connections

Use a trusted host with Python 3.10+. Grant read and create access only to the intended project. Use **gh auth login** for GitHub.com. Other tokens use hidden input with optional OS encryption after verification. Revoke credentials in the provider account when no longer needed. Check custom required fields and notifications before creating. Rendering of Markdown and Mermaid varies by tracker.

| Key | Official API | Destination and authentication |
|---|---|---|
| G | [GitHub Issues](https://docs.github.com/en/rest/issues/issues) | owner/repository, gh CLI with Issues read/write |
| L | [GitLab.com](https://docs.gitlab.com/api/issues/) | numeric project ID, API access token |
| J | [Jira Cloud](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/) | site-slug/project-key/issue-type-ID, account email and site-compatible API token |
| D | [Azure Boards](https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/work-items/create?view=azure-devops-rest-7.1) | organization/project/User Story, work items read/write PAT |
| N | [Linear](https://linear.app/developers/graphql) | team UUID and personal API key |
| A | [Asana](https://developers.asana.com/reference/createtask) | project GID and personal access token |
| C | [ClickUp](https://developer.clickup.com/reference/createtask) | list ID and personal token |
| T | [Trello](https://developer.atlassian.com/cloud/trello/rest/api-group-cards/) | list ID, API key and user token |
| O | [Zoho Projects US](https://projectsapi.zoho.com/api-docs/issues) | portal-ID/project-ID and OAuth access token |

This wizard creates individual issues, work items, cards or tasks. It does not mirror edits or delete items. Test with a sandbox project before production use.

```mermaid
flowchart TD
  F[Feedback or Markdown] --> E[Editable draft]
  E --> A{Request AI?}
  A -->|SEND| R[Review proposed text]
  R --> E
  A -->|Ready| P[Preview and choose tracker]
  P --> C{CREATE approved?}
  C -->|No| E
  C -->|Yes| T[Post once and read back]
  T --> V[Verify result or reconcile uncertainty]
```

## Review a GitHub workflow

![Review a GitHub workflow workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## GitHub product administration

Use **M** from the unified GitHub menu on the trusted workstation where you exported
product.json. Or use **G** from the [SDLC product wizard](https://github.com/kabiliravi/agentic-sdlc-skill-pack/tree/main/.agents/skills/00-orchestration/agentic-software-product-builder).
The standalone command from this folder is `python scripts/product_github.py path/to/product.json`.
Review the exported snapshot including the issue titles. The brief stays local.

Install [GitHub CLI](https://cli.github.com/), run `gh auth login --hostname github.com`,
then `gh auth status`. The administrator uses the active account. Review the
[project command permissions](https://cli.github.com/manual/gh_project) and your
owner's policies. Project management needs project access. Creating workflow
files needs workflow write access. For GitHub CLI OAuth, request those permissions
when needed with `gh auth refresh -h github.com -s project -s workflow`.
Never enter tokens into the product fields. Copilot uses a separate sign-in.

- `Manage GitHub MVP` - Select the product.json file from a GitHub-only plan. Custom stacks remain local.
- `Status / reconcile` - S checks repository identity, project link, issue membership, starter files and the five most recent runs. A 404 may indicate missing access. Verify ownership before creating anything.
- `Initialize local Git` - L creates local Git metadata offline after INIT and the product slug. It does not contact GitHub.
- `Create or find GitHub repository` - A checks GitHub first. It reuses a matching repository or offers to create one with a README. Review the GitHub template for the selected open-source license. Fill placeholders and verify terms. Undecided, custom and EULA plans require private visibility and separate approved terms.
- `Create or link` - B reuses one exact project title owned by the chosen account or creates it, then links the repository. Check the project number and visibility.
- `Sync feature` - C creates issues with separate [feature] and [issue] title prefixes and links them to the board. Matching titles are reused, including closed issues. Do not rename items mid-sync.
- `Install Actions` - D adds missing issue templates, Copilot instructions and a CI smoke check. Review the default branch and workflows first. Each file is a commit and may trigger existing automation. A protected branch may reject direct writes. Use a reviewed pull request in that case.
- `Preview exported` - P redisplays the snapshot. Type the requested step letter and owner/repository only after verifying permissions. Use 0 to return.

### Recover an existing planning folder

Already have product.json? Skip WRITE. Use **G** in the builder and type OPEN to start
the trusted DevOps adapter, or run this example from PowerShell or Git Bash.

```sh
python -B F:/projects/agentic-devops/.agents/skills/cicd/github/scripts/product_github.py F:/projects/agentic-website-builder --guided
```

1. **W** starts the guided launch. It calls GitHub through gh to check the account and repository.
   Use **H** to sign in if needed. Confirm **A owner/product** only for a new repository.
2. Type **LINK product** to initialize Git in the export folder and connect the default branch.
3. Review the generated .agents/skills launchers, product skill and scripts, MVP summary,
   Copilot instructions and automation. Enter accepts the proposed commit title.
   Ctrl+O accepts the body. Close the preview with Q. **PUSH owner/product** commits
   the reviewed files and pushes them to the default branch. Actions may run.
   The adapter compares the remote commit ID with the local one.
4. **B** creates or links the MVP Project. **C** separately publishes approved work item titles.
   The draft excludes raw planning files, budgets, titles and the private brief.
5. Use **T** after an interrupted push to verify or retry the draft. For offline work,
   **L** initializes Git and **O** generates local files. Return with **W** when connected.
   Review conflicting files or history before continuing. The adapter never force pushes.


## Walk through the task

1. Select local workflow YAML.
2. Identify trigger events.
3. Inspect token permissions.
4. Review action references.
5. Preview repository scaffold separately.
6. Check protected release paths.

Trace permissions per job. Require review for publishing from trusted refs.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For github, what evidence should I gather before I proceed from "Inspect token permissions" to "Review action references"? How can I verify the result of "Check protected release paths"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Approvals and AI credentials

For GitHub product approvals such as `B owner/product`, press Tab to complete the
displayed command. Review the target before pressing Enter. A blank Enter cancels.
Use **C** to resume issue sync. The adapter matches existing titles, requests missing
links and checks the board again before reporting any unresolved issue URLs.

In **@** AI help, enter or reuse a token before selecting a model. Choose SAVE when offered after verification. Use U to reuse, N to replace, O for one session or F to forget.
Windows uses DPAPI and Linux uses systemd-creds under the current user.
If encryption fails, the new token stays in memory for this session only.
Copilot and GitHub CLI sign-in are separate. SEND approves the displayed prompt.

## Guided operations and AI

Highlight **github** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Inspect token permissions.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Check protected release paths.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

## Menu help

Highlight a row and press **?** to read its guide. Scroll with arrows or Page Up/Down,
search with **/** and return with **Q** or Esc. For [provider keys and menu controls](../../common/README.md),
open **@**, highlight a provider and press **?** before signing in.

---

[GPL v3 only](../../../../LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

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

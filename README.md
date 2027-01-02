# infra-agent-skills

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

[Browse illustrated workflows](#illustrated-skill-catalog) | [Enterprise AI and RAG lab](docs/README.md)

[![License: GPL v3 only](https://img.shields.io/badge/License-GPLv3--only-blue.svg)](LICENSE)

SPDX-License-Identifier: GPL-3.0-only

A library of portable [Agent Skills](https://agentskills.io/) for safe DevOps and
infrastructure work. Skills are Markdown instructions, not autonomous deployment
tools: the agent still needs appropriate tools, scoped access, and human approval.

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

Open folders with Enter. Select **..** or press Esc to go up one level. The root has no parent row.
Open **databases** and choose [MongoDB](.agents/skills/databases/mongodb/README.md)
or [MySQL](.agents/skills/databases/mysql/README.md). J opens the browser on this machine without SSH. C opens saved connection strings.
Use M then A for native authentication setup and U after login for users and roles.
Both database grids offer J for JSON filters, export and import by ID or primary key. MySQL offers O to open SQL
and Ctrl+S for file actions. After target selection D checks the driver, B connects
and M opens server setup. Inside a database, Enter shows a paged grid, F combines
filters, E edits a command batch, A opens administration, K backs up and T restores.

The full catalog groups GitHub, Git Operations and Bitbucket under **git**.
After selecting a target, press T for additional Git tools and preferences,
or choose a provider. Bitbucket access keys and REST tools are under **3 then T**.
The standalone launchers and their individual logs remain available.

Choose **1 GitHub**, **2 GitLab**, **3 Bitbucket** or **4 Other Git server**
for a custom host. Then choose the next step.

| Key | Task |
|---|---|
| C | Paste a clone URL and choose a local workspace. Review the destination before APPLY. |
| L | Choose a local checkout from the grid. E enters a new path or adds a missing origin. |
| H | Reopen a saved checkout or URL for this provider. |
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

From the root launcher, choose GitHub then T for feedback, wiki, API and
publication tools. Choose GitLab then T for GitLab CI and API tools.

## Guided review and run history

In skills using the shared Python action menu, use these controls after selecting the target.

At the action menu press **7** to review an action. Choose **H** for help,
**B** to back out or **C** to continue with the usual checks and approvals.
**8** lists recorded actions and **9** opens the latest. **Z** opens session logs.
A selection records intent. Verify the outcome before repeating a change.

Receipts live in the skill's temporary log directory under `runs` on the
executing host. They can expire. They contain the action key, fixed events
and, where available, declared prerequisites and their status. They omit raw
command output and user input. Use the service's own history for authoritative
results. In plain mode enter a run number or press Enter to leave the list.

Jenkins keeps guided builds and build history. VirtualBox uses 7 for local role review and H for job history. Native Python bootstrap scripts run independently.

In a full terminal, press **A** in the viewer to prepare an AI draft with the
path and evidence. Use **/sources** to add text files or public HTTPS sources.
Review the request with **Ctrl+O**, then **E** to edit or **S** to send.
**F8** copies loaded text and **F9** copies the path when available.
Scroll up during streaming, use **End** to follow again and **Esc** to review
cancellation. Check the displayed Markdown path under `~/.config/skill-cli/reports`
on the executing host. **Save As** creates another copy.

## Jenkins Docker SSH repair

Open a failed build, close the console and choose **M** then **G** for
[guided SSH trust repair](.agents/skills/cicd/jenkins/README.md#repair-a-docker-ssh-bind-failure).
The optional checkout check can supply reviewed repair suggestions.

## SSH sign-in and Tab completion

Use **S** (or **U**) for Linux with python3 and **W** for Windows with python.
Both require Python 3.10+ and an interactive SSH terminal. **K** (Linux) and
**V** (Windows) select an explicit private key. Each uses one SSH process for
hostname verification, transfer and execution. SSH password saving is optional on previously verified direct hosts. Use **B** for bootstrap or compatibility when Python is unavailable.
That option may open multiple connections. An SSH agent can avoid repeated prompts.
The native Python installer has its own connection flow.

SSH displays the detected hostname and stages the skill automatically after login.
Verify the SSH destination and host key before connecting. For ordinary saved
defaults, Enter accepts the default. The shared editor also offers Tab for
supported confirmation phrases. Passwords and tokens have no completion.
A server sudo prompt authorizes local administration separately from SSH.

In Jenkins guided Docker repair, **S**, **K** and resumed SSH automatically
use one Linux session. If the server lacks Python, use standalone Docker setup
to prepare it first. A new repair session authenticates again.

## Right-to-left text in the terminal

Type Persian, Arabic or Hebrew in normal reading order. The interactive viewer
and editor use the system ICU library for display. JSON, search, undo and the
editor's built-in copy commands use the original Unicode text. Selecting the
rendered screen with the terminal mouse can copy display glyphs instead.

If the terminal already handles bidirectional text and the line appears
reversed, set `SKILL_CLI_RTL=native` before starting the CLI. In PowerShell
use `$env:SKILL_CLI_RTL = 'native'`. In a POSIX shell use
`export SKILL_CLI_RTL=native`. Unset the variable to restore the default.
Systems without ICU rely on the terminal's own rendering.

Tab completes a partial entry and cycles through matching suggestions.
Use Left and Right to edit the text and Enter to confirm.

## Terminal coding assistant

The CLI skills share an AI assistant. [Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md) shows how to review a failed build, approve a proposed change and verify the result.

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](.agents/skills/common/README.md#terminal-coding-assistant).

## SSH access for Jenkins

Start in the [Jenkins deployment credential wizard](.agents/skills/cicd/jenkins/README.md) to generate or reuse a key, authorize access and store the credential. Jenkins invokes shared SSH operations directly. [Linux server administration](.agents/skills/onprem/linux-server-admin/README.md) offers standalone authorization and testing of existing keys. Test SSH and SCP independently before authorizing a release.

![Jenkins access workflow](.agents/skills/cicd/jenkins/assets/ssh-access.png)

## Licensing and commercial options

Copyright © 2026 Nasim Kabiliravi for his original material. The community edition uses the [GNU General Public License version 3 only](LICENSE) (`GPL-3.0-only`). Earlier releases retain their original grants. Other authors retain their rights.

Nasim Kabiliravi, acting as an individual, welcomes [commercial licensing inquiries](COMMERCIAL-LICENSING.md) for components he is authorized to license separately. Commercial use under the GPL does not require payment.

Review [generated outputs](GENERATED-OUTPUTS.md), [contributions](CONTRIBUTING.md), [third-party notices](THIRD-PARTY-NOTICES.md), [trademarks](TRADEMARKS.md) and [licensing guide](legal/README.md).

## Launch a GitHub MVP

Open **github → M** to review a product.json from the
[Agentic SDLC product builder](https://github.com/kabiliravi/agentic-sdlc-skill-pack/tree/main/.agents/skills/00-orchestration/agentic-software-product-builder).
[Administer the repository, project, backlog and Actions](.agents/skills/cicd/github/README.md#github-product-administration)
with separate approvals and verification.

## Wiki publishing

Edit the READMEs here. The [wiki](https://github.com/kabiliravi/agentic-devops/wiki) is generated from these files.
See [publishing and local preview](docs/README.md#wiki-publishing) for setup and recovery.

## Context help

Press **?** on a highlighted skill, action or provider to open read-only help.
Use the arrows, Page Up/Down and **/** to search. **Q** or Esc returns without running the action.
In line mode use **?** followed by the shortcut, for example **?G** on the AI provider menu.
[API keys for all 12 options and menu controls](.agents/skills/common/README.md).

## Multiline editor

After reading an AI troubleshooting response press **Q**. Choose **M** to read
and copy the steps manually, **G** to specify an option for guided execution
with individual approvals, or **B** to continue chatting. Check the workspace
and execution host before approving anything.

Viewers and editors leave mouse selection to the terminal by default.
Drag and use your terminal copy shortcut (Ctrl+C in Windows Terminal).
For keyboard selection use Shift+arrows or F6 then arrows. Ctrl+C or F7
copies that selection. F8 copies everything. Paste into editable text with
Ctrl+V on Windows or your terminal paste shortcut.

AI questions and diagnostic excerpts open a scrollable editor in an interactive terminal.
Type or paste text. Enter adds a line. **Ctrl+O** accepts the text into the current form.
**Ctrl+X** or Esc cancels. Confirm discarding modified text with **y** and Enter.
At the AI preview, type **EDIT** to revise the whole request. Only **SEND** transmits it.

| Task | Keys |
|---|---|
| Move | Arrows, Home, End, Page Up, Page Down, Ctrl+L for a line |
| Select | Ctrl+T to mark, then move, or Ctrl+A for all |
| Copy, cut, paste | Ctrl+Y, Ctrl+K, Ctrl+U using an in-memory clipboard |
| Find, find next, replace a match | Ctrl+W, Ctrl+N, Ctrl+backslash |
| Undo, redo, help | Ctrl+Z, Ctrl+R, Ctrl+G |

Without a selection, copy and cut apply to the current line. Use your terminal's paste shortcut
for external text. Keep secrets out of visible fields. Log viewing remains read-only.
The editor never writes a file or runs the buffer. Use the separate **DRAFT** prompt for
AI change proposals. In a plain terminal follow the line prompts. A single period ends
multiline input and `/cancel` abandons it when those instructions are displayed.

## Guided operations and AI

From the repository root run `bash .agents/skills/start.sh` or `.agents\skills\start.bat`.
Highlight a skill with the arrow keys and press **!** to follow its README one step at a time.
Open the folders leading to the skill first. **O** opens the actual tool and returns to the
same step when you exit. **D** records your review and advances. **P** goes back and **N**
revisits an unlocked step. **Z** opens logs, **A** asks for help and **X** leaves the walkthrough.
Review marks live only for this walkthrough. They never execute a command or certify its result.

| Developer task | Controls | Code |
|---|---|---|
| Follow a procedure without a model | Highlight a skill, press **!** | [Catalog walkthrough](.agents/skills/common/catalog.py) |
| Diagnose a step with LangChain | **A**, provider, **H**, question, preview, **SEND** | [Provider invocation](.agents/skills/common/skill_ai.py) |
| Run guide retrieval with LangGraph | **@**, provider, **R**, question, **L** | [Retrieval graph](.agents/skills/common/enterprise_ai.py) |
| Propose a script improvement | **@**, provider, **C**, select a file, review, **SEND**, optional **DRAFT** | [Assistant](.agents/skills/common/skill_ai.py) |

[Trace a request from the menu to the model](docs/README.md#developer-execution-paths).

For Jenkins choose **R** after connecting. [Browse, submit, track, and diagnose a build](.agents/skills/cicd/jenkins/README.md#guided-jenkins-build).

## Resume an interrupted CLI

The catalog highlights the last skill or phase. Select R in the target menu
to review the previous connection. S also offers the saved SSH host, port
and login. Press Enter to accept a default or type a replacement. F clears
the current target. Jenkins host suggestions have separate saved targets.

After connecting, R reopens the last action for review. F in the action
menu clears saved inputs on that machine. Settings live under
~/.local/state/skill-cli in the operating system account's home directory.
Remote actions are saved on the remote machine. Authentication, host
confirmation and change approvals are requested again. Interrupted writes
require reconciliation and temporary drafts must be previewed again.

## Interactive catalog

From this trusted checkout, open Git Bash and run `sh .agents/skills/start.sh`.
Windows users can run `.agents\skills\start.bat`. Use Python 3.11+ for Jenkins.
All 20 skills have interactive entries. Choose by letter or arrows and Enter.
Page Up/Down changes pages. X returns from a child or exits the catalog.
The catalog rediscovers skills each time a child exits. New skills without
a launcher open in a read-only guide until a CLI is provided.

### Unified GitHub menu

Open **github** under CI/CD. A and B cover Actions review and local scaffolding,
N checks repository names, W opens wiki tools, E opens GitHub REST and L opens GitLab CI and its API.
See the [combined guide](.agents/skills/cicd/github/README.md) for provider and publishing details.

### Diagnostics and reports

The following skills share the same controls. Select L for local work or S for
Linux or Windows SSH. The target selector offers setup shortcuts for relevant
Docker, Java and Python prerequisites. On that host choose A or B for a task,
D for discovery, C for installed versions, P for the guide and Z for events.
R asks for fresh inputs before repeating a check. F forgets the action and
summary. G and SAVE export the last summary to a new JSON file in the selected
directory. The report excludes raw command output and account identifiers.

| Skill | A | B |
| --- | --- | --- |
| github | Review workflow permissions and triggers | Choose a built-in project template (local preview) |
| aws-infra | Verify AWS account and region | Check CloudFormation stack status |
| azure-infra | Verify Azure subscription and tenant | Check resource group state |
| gcp-infra | Verify Google Cloud project | Count enabled project services |
| docker-build | Review Dockerfile and ignore rules | Inspect local image runtime settings |
| kubernetes-ops | Verify context, namespace and permissions | Summarize deployment readiness |
| ansible-config | Count static INI inventory groups and hosts | Review playbook task and rollout markers |
| terraform-opentofu | Review module and state markers | Check formatting without changing files |
| local-dev-env | Inventory project manifests | Check Compose and cluster tools |
| monitoring-logging | Evaluate request error budget | Check Prometheus rule files with promtool |
| linux-server-admin | Check Linux disk and memory headroom | Check a systemd service |
| onprem-provisioning | Estimate VM capacity with a reserved margin | Review host CPU and storage capacity |
| infra-security-scanning | Summarize an existing Trivy JSON report | Summarize Checkov JSON gate counts |
| secrets-management | Check Vault KV v2 rotation metadata | Review SOPS encryption markers |

Run checks with trusted executables and configuration in the intended
account. Use absolute paths on the selected machine. The SSH session runs on
that host with its own tools, files and authorized login. The CLI does not
forward workstation credentials. Review permissions and expected targets
before connecting. CLI checks require the relevant provider or project tools.

Static reviews flag text patterns for human review. They cannot establish
deployment safety or replace provider validation. The GitHub scaffold action
offers CREATE after a local preview. No remote repository, infrastructure
change, publication or deployment is submitted by these diagnostic actions.
See each skill guide for broader operations and recovery procedures.

Jenkins, Docker setup, Java, Python and VirtualBox retain their specialized
menus. VirtualBox accepts 0 or X and retains its H job history. Use Z at the
role menu for read-only session events. Python's native bootstrap launchers
also work on machines that do not yet have Python.

### Jenkins host and remote setup

| Setup | Jenkins home or relevant prerequisites | Connected controller |
| --- | --- | --- |
| Docker | D | O |
| Java | J | M |
| Python | Y | S |

Choose S for SSH, L for this computer or X to return. The connected controller
suggests its URL hostname. Use the actual Jenkins VM when the build runs there.
Override reverse proxies, tunnels and separate agent addresses. A containerized
executor needs the CLI inside its image and access to an approved Engine.

Use OpenSSH with an authorized login. Jenkins home suggests the last controller
hostname, excluding the HTTP port and path. Confirm the actual build machine.
At first contact, compare the fingerprint with a trusted VM console before
accepting the OpenSSH prompt. For Linux ED25519 run
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` at that console.
Changed keys are refused. Stop and investigate a mismatch. Later probes,
transfers and redirected runs require a known key.
The VM requires Linux sshd or [Windows OpenSSH Server](https://learn.microsoft.com/windows-server/administration/openssh/openssh_install_firstuse).
If the service is missing, enable it from the VM console first. Supply the SSH port
(default 22) and account separately. Check the reported OS and type the detected
hostname. SSH handles authentication. Installation approval is separate.

Docker and Java use Python 3.10+ on the destination. If missing, the catalog offers
the Python setup helper on that same host. The SSH transport temporarily stages a
verified archive of skill scripts and the plan in the login home, then runs the
menu from temporary storage. It removes the archive before launch and cleans up
the working directory on normal exit. After an interruption inspect the named
archive, temporary folder and package status before retrying. Event logs and
resume state stay on the target. Verify tools under the Jenkins service account.

Z opens the latest managed event log in the catalog or current skill. F lists
skill/file paths with local timestamps. N, C and M sort by name, creation and
modification. A/D select ascending/descending. Enter opens a file. Arrows,
Page Up/Down and Home/End scroll. Use / to search, Tab for next, U to refresh and
Q or Esc to return. The viewer is read-only. It shows up to 512 KiB per file.
Redirected output prints a short preview. Logs stay in private temporary folders.

The shared runtime lives in `.agents/skills/common`. Keep the portable UI
copies in sync when updating the shared module for standalone exports.

## Environments

- **Public cloud:** AWS, Azure, and Google Cloud accounts and managed services.
- **Local machine/desktop:** Linux, macOS, Windows/WSL2, and disposable dev clusters.
- **On-prem datacenters:** physical servers, hypervisors, networking, and storage.

## Skills

| Name | Category | Purpose |
| --- | --- | --- |
| [aws-infra](.agents/skills/cloud/aws-infra/SKILL.md) | cloud | Provision AWS with least-privilege IAM, safe networking, and cost controls. |
| [azure-infra](.agents/skills/cloud/azure-infra/SKILL.md) | cloud | Manage Azure resources, RBAC, networks, and budgets. |
| [gcp-infra](.agents/skills/cloud/gcp-infra/SKILL.md) | cloud | Manage Google Cloud projects, IAM, networks, and spending. |
| [terraform-opentofu](.agents/skills/iac/terraform-opentofu/SKILL.md) | iac | Plan and apply modular infrastructure with protected remote state. |
| [ansible-config](.agents/skills/iac/ansible-config/SKILL.md) | iac | Configure hosts using scoped inventories and idempotent playbooks. |
| [docker-setup](.agents/skills/containers/docker-setup/SKILL.md) | containers | Check Docker locally or over SSH, install Linux Engine or the Windows CLI. |
| [docker-build](.agents/skills/containers/docker-build/SKILL.md) | containers | Build minimal, multi-stage, hardened container images. |
| [kubernetes-ops](.agents/skills/containers/kubernetes-ops/SKILL.md) | containers | Deploy, debug, and operate Kubernetes and Helm safely. |
| [git-operations](.agents/skills/cicd/git-operations/SKILL.md) | cicd | Browse GitHub, GitLab and Bitbucket workspaces and files, manage Git remotes and checkouts, and run GitHub Actions. |
| [github](.agents/skills/cicd/github/SKILL.md) | cicd | GitHub repositories, Actions, wiki synchronization, GitLab CI checks and API browsing. |
| [java](.agents/skills/frameworks/java/SKILL.md) | frameworks | Discover, install and test a JDK locally or over SSH. |
| [python](.agents/skills/frameworks/python/SKILL.md) | frameworks | Detect the OS and set up Python 3.11+ locally or over SSH with interactive privilege selection. |
| [bitbucket](.agents/skills/cicd/bitbucket/SKILL.md) | cicd | Explore Bitbucket Cloud REST APIs with a scoped token and link Jenkins SSH credentials to repository access keys. |
| [jenkins](.agents/skills/cicd/jenkins/SKILL.md) | cicd | Install a local controller or connect to self-hosted and managed Jenkins to create Pipelines, trigger builds and inspect queues and agents. |
| [mongodb](.agents/skills/databases/mongodb/SKILL.md) | databases | Browse collections, run JSON commands, administer, back up and deploy MongoDB. |
| [mysql](.agents/skills/databases/mysql/SKILL.md) | databases | Browse tables, run SQL batches, administer, back up and deploy MySQL. |
| [local-dev-env](.agents/skills/local/local-dev-env/SKILL.md) | local | Set up desktop tools, Compose, and kind/minikube environments. |
| [virtualbox-operations](.agents/skills/onprem/virtualbox-operations/SKILL.md) | onprem | Use a [resumable role menu](.agents/skills/onprem/virtualbox-operations/README.md) for [Debian guest management across hosts](.agents/skills/onprem/virtualbox-operations/references/hosts.md), headless provisioning, health checks, backup, recovery and guarded retirement. |
| [onprem-provisioning](.agents/skills/onprem/onprem-provisioning/SKILL.md) | onprem | Provision bare metal, PXE, and Proxmox/VMware workloads. |
| [linux-server-admin](.agents/skills/onprem/linux-server-admin/SKILL.md) | onprem | Manage Linux services, Unix inventory, Webmin modules and configuration backups. |
| [monitoring-logging](.agents/skills/observability/monitoring-logging/SKILL.md) | observability | Operate Prometheus, Grafana, Loki, and OpenTelemetry. |
| [secrets-management](.agents/skills/security/secrets-management/SKILL.md) | security | Manage Vault, SOPS, and cloud secret stores without exposing values. |
| [infra-security-scanning](.agents/skills/security/infra-security-scanning/SKILL.md) | security | Triage infrastructure and image findings with Trivy, Checkov, and tfsec. |

## Start VirtualBox Operations

Open [the skill directory](.agents/skills/onprem/virtualbox-operations/) and run `./start.sh` on macOS, Linux or BSD, `.\start.bat` in Windows PowerShell, or `start.bat` in Command Prompt. The launcher checks Python first. Choose **1** for the physical host, **2** inside a guest or **3** on a trusted client. Use **T** for dependency setup and **G** for Git operations.

On Windows, run `.\start.bat` even when PowerShell blocks scripts. With Python 3.8+ and TLS installed, it opens the menu directly without changing execution policy. Restart an open launcher after an update.

- **New VM**. Choose **1 Physical host** then **3 Create a headless VM**. [Find an ISO](.agents/skills/onprem/virtualbox-operations/README.md#find-and-verify-a-guest-iso) online or use local media. For Debian, Enter selects the current netinst release. Ubuntu prioritizes LTS. Choose a download folder and verify the checksum. You can stop after downloading or [configure an unattended install](.agents/skills/onprem/virtualbox-operations/README.md#configure-and-install) on a compatible x86 host. Download, creation and installation each require approval.
- **Existing VM**. Inspect with **1 then 2**. For one powered-off CPU, RAM or adapter 1 cable change, choose **1 then 9** or **1 then 19** when Debian extensions are available. See the [host guide](.agents/skills/onprem/virtualbox-operations/references/hosts.md) for Windows, macOS, Debian, RHEL, Fedora, CentOS and BSD prerequisites and recovery. Native NetBSD hosting remains unverified.

Choose **H Job history** to [resume an unfinished setup, search results or clear history](.agents/skills/onprem/virtualbox-operations/README.md#job-history-and-saved-drafts). The launcher keeps private JSON records under `~/.virtualbox-operations/`. At a UUID confirmation, type the complete action, press Tab to fill in the UUID, verify the target and press Enter.

VirtualBox Operations [suggests editable target details](.agents/skills/onprem/virtualbox-operations/README.md#editable-defaults) across steps in one session. From a workstation choose **4 Remote physical host** to [run the host menu over SSH or transfer scripts and reports with SCP](.agents/skills/onprem/virtualbox-operations/README.md#remote-physical-host-over-ssh-and-scp).

For [remote Linux health checks](.agents/skills/onprem/virtualbox-operations/README.md#remote-linux-health-checks), choose **5** for a guest or **4 → select server → 6** for a physical host. Stream the sampler over SSH or copy it to the login user's home with SCP and run a verified copy. The dashboard stays on the workstation.

For a [VM performance dashboard](.agents/skills/onprem/virtualbox-operations/README.md#vm-health-dashboard) on a Debian host choose **1 → 11 → select VM → 3**. Run all checks or select network, latency, disk I/O, CPU or memory. The launcher prints trends and saves a private HTML report.

For a complete client diagnostic run choose **3 → 2**. For application checks alone choose **3 → 3**. See the [operator guide](.agents/skills/onprem/virtualbox-operations/README.md#open-the-menu) for prerequisites, checkpoints and recovery limits.

Follow the [current menu path](.agents/skills/onprem/virtualbox-operations/README.md#menu-navigation). Where offered, **B** goes back one menu, **M** returns to role selection and **R** reopens the last role or paused workflow.

Interactive terminals show **bold menu keys**, color-coded results and progress during long operations. See [terminal display and progress](.agents/skills/onprem/virtualbox-operations/README.md#terminal-display-and-progress) for plain text, ASCII and reduced motion.

Role selection, host, guest and client tools, installation and nested menus show an icon beside each choice in supported terminals. Select by number or letter. The guarded power menu uses a distinct icon for each choice, including **1 🛑 Stop**, **4 🟢 Start** and **0 🔙 Cancel**. The [complete action table](.agents/skills/onprem/virtualbox-operations/README.md#guarded-shutdown-restart-and-cpu-change) lists all eight choices.

For Debian recovery, choose **1 → 17** to diagnose ownership and [repair an unreadable root-owned settings file after shutdown](.agents/skills/onprem/virtualbox-operations/README.md#repair-a-root-owned-settings-file-after-shutdown). Use **1 → 18** for [guarded power operations and CPU changes](.agents/skills/onprem/virtualbox-operations/README.md#guarded-shutdown-restart-and-cpu-change). From a trusted workstation choose **3 → 4** to check SSH, Webmin and applications.

## Medium articles

- [Why I cut a Debian VM from eight vCPUs to two](articles/medium/why-i-cut-a-debian-vm-from-eight-vcpus-to-two.md) — a production case study with a separate walkthrough for building a fresh Debian test VM.
- [How I plan a VirtualBox CPU change from the terminal](articles/medium/changing-virtualbox-resources-from-the-terminal.md) — a Debian walkthrough with a Windows host example, offline changes, verification and rollback.

## Use with coding agents

Skills live in `.agents/skills/<category>/<name>/`.
For clients requiring flat discovery, copy the entire skill directory, including its scripts and
supporting files, to the target project's discovery location.

| Agent | Project-local installation |
| --- | --- |
| Claude Code | `.claude/skills/<name>/SKILL.md`; ask Claude to use the skill or invoke `/<name>` where supported. |
| GitHub Copilot | `.github/skills/<name>/SKILL.md` in a client supporting Agent Skills; ask Copilot to use the named skill. |
| OpenAI Codex | `.agents/skills/<name>/SKILL.md` in current clients; request the skill by name (for example `$terraform-opentofu`). |
| Google Antigravity | `.agents/skills/<name>/SKILL.md` in the workspace. |
| Cursor | `.cursor/skills/<name>/SKILL.md` in clients with Agent Skills support; ask the agent to use the named skill. |

If native discovery is unavailable, explicitly attach the chosen `SKILL.md` and
its referenced files to the conversation and ask the agent to follow it.
Do not treat `AGENTS.md` as a replacement for loading a skill. Review instructions
and scripts before allowing any execution; copying a skill does not grant consent.

Example from a local checkout (set these paths for your machine):

```sh
LIBRARY=/absolute/path/to/infra-agent-skills
PROJECT=/absolute/path/to/your-project
mkdir -p "$PROJECT/.claude/skills"
cp -R "$LIBRARY/.agents/skills/iac/terraform-opentofu" "$PROJECT/.claude/skills/"
```

Then ask: “Use terraform-opentofu to inspect this staging workspace and propose a
plan. Do not apply anything until I approve the exact plan and target.”

## Repository layout

```text
.agents/skills/<category>/<name>/SKILL.md
  scripts/       # optional reviewed helpers
  references/    # optional longer documentation
  assets/        # optional templates
templates/SKILL.template.md
scripts/validate_skills.py
.github/workflows/validate.yml
AGENTS.md
CONTRIBUTING.md
SECURITY.md
```

## Safety principles

1. Identify the environment first: cloud account/subscription/project, cluster
   context and namespace, or host/hypervisor and storage targets.
2. Prefer read-only inspection and dry runs (`terraform plan`, `kubectl diff`,
   Ansible `--check`) before proposing changes.
3. Require explicit user confirmation before any destructive or production-affecting
   action. Approval is specific to the target, scope, and reviewed change.
4. Never print, log, or commit secrets; redact diagnostics and use scoped,
   short-lived credentials. State, plans, and rendered configuration can be sensitive.
5. Always provide verification and rollback steps. Back up stateful data first;
   reverting configuration cannot recover deleted data.

## Contributing and validation

See [CONTRIBUTING.md](CONTRIBUTING.md) to add a skill or run the same checks as CI.
Participation follows our [Code of Conduct](CODE_OF_CONDUCT.md). Report
vulnerabilities using [SECURITY.md](SECURITY.md), not public issues.

## License

See [Licensing and commercial options](#licensing-and-commercial-options).

## Encrypted login

After a successful supported login, type SAVE to remember the account and token
for that service and target. Press Enter to skip. On later logins, choose U
(or Enter) to reuse, N to replace after verification, O for one session, or
F then FORGET to delete the local copy. Clearing resume data is separate.
For Git checkout tokens, Jenkins verifies credential creation. Run a checkout
to confirm repository access.

The CLI stores encrypted records under ~/.local/state/skill-cli-vault using
Windows user DPAPI or Linux systemd-creds --user. Without a working backend
it cannot save. Set SKILL_NO_VAULT=1 for one-time entry. Only save on trusted
accounts, since processes running as that user can decrypt records.
Verify the endpoint before reuse, especially when forwarding a local port.
Remote Jenkins API login requires explicit HTTP approval each session before vault
access. SAVE remembers the login for that exact URL. Local encryption leaves the
network connection exposed. Prefer HTTPS or a verified SSH tunnel.
The OS manages key protection. No application key pair or token belongs in Git.
Sudo, provisioning passwords and external CLI logins remain separate.

## SSH login keys

In the shared target menu choose S for normal SSH or K to select an existing local
login key, including one in a subdirectory. The CLI passes the path to OpenSSH
for this connection and asks again on resume. Keep repository deploy keys separate.

## Optional LangChain assistant

Press @ in the catalog or a skill menu. Use /ai at a nonsecret shared UI text
prompt. For direct use run python scripts/skill_ai.py inside the skill directory.
Normal workflows require no provider packages or AI credentials.

1. Choose O OpenAI, C Claude, G Gemini, Q Groq, H GitHub Copilot, A Google Antigravity,
   Z Azure OpenAI, F Microsoft Foundry, V Vertex express, L local, T CrewAI or M AutoGen. Use an API account with model access. Select a model ID available
   to you. Copilot needs a fine-grained token with Copilot Requests permission
   and the Copilot runtime. Antigravity uses a Gemini API key. SDK support varies
   by platform. Use Python 3.12 for the widest compatibility.
2. If dependencies are missing, INSTALL uses pip and an isolated provider
   environment under ~/.local/share/skill-cli-ai on the displayed host. Use a
   trusted workstation and a nonprivileged account. To run locally for an SSH
   target, open help before connecting. Enter a hidden API token when prompted.
   After a successful call SAVE offers encrypted reuse through the OS vault.
   U reuses, N replaces, O uses a one-time token and F forgets the saved entry.
3. H troubleshoots a typed question with optional pasted diagnostic lines.
   R retrieves relevant guide excerpts. C proposes a script change or skill customization. Choose a numbered file or
   skip it. Review the preview including any prior exchange. Redaction is best
   effort. Never send credentials, private data or proprietary code without permission.
   SEND approves a provider workflow. Agent teams can incur charges for multiple calls.
4. DRAFT saves a customization response as Markdown under ~/.local/share/skill-cli-ai/drafts.
   Review changes on a branch, test locally and revert the branch if needed.
   Suggestions do not execute commands or modify source files. X returns to the skill.
   To uninstall, remove only the provider environment you installed after verifying its
   path. Forget tokens separately in the provider prompt and revoke them at the issuer.

## Illustrated skill catalog

[Enterprise AI lab and interview map](docs/README.md) | [Editable platform diagrams](docs/diagrams/platform.drawio) | [Wiki navigation](https://github.com/kabiliravi/agentic-devops/wiki)

![Hybrid retrieval across this catalog](docs/diagrams/retrieval.png)

Open a guide to see its workflow, operator decisions and practice question. The wiki displays generated copies of these same guides. Each skill includes a PNG and its editable draw.io source.

| Category | Guide | Workflow |
| --- | --- | --- |
| cicd | [SSH access for one repository](.agents/skills/cicd/bitbucket/README.md) | [PNG](.agents/skills/cicd/bitbucket/assets/workflow.png) / [draw.io](.agents/skills/cicd/bitbucket/assets/workflow.drawio) |
| cicd | [Review a GitHub workflow](.agents/skills/cicd/github/README.md) | [PNG](.agents/skills/cicd/github/assets/workflow.png) / [draw.io](.agents/skills/cicd/github/assets/workflow.drawio) |
| cicd | [Diagnose a failed checkout](.agents/skills/cicd/jenkins/README.md) | [PNG](.agents/skills/cicd/jenkins/assets/workflow.png) / [draw.io](.agents/skills/cicd/jenkins/assets/workflow.drawio) |
| cloud | [AWS account verification](.agents/skills/cloud/aws-infra/README.md) | [PNG](.agents/skills/cloud/aws-infra/assets/workflow.png) / [draw.io](.agents/skills/cloud/aws-infra/assets/workflow.drawio) |
| cloud | [Azure resource verification](.agents/skills/cloud/azure-infra/README.md) | [PNG](.agents/skills/cloud/azure-infra/assets/workflow.png) / [draw.io](.agents/skills/cloud/azure-infra/assets/workflow.drawio) |
| cloud | [Google Cloud project verification](.agents/skills/cloud/gcp-infra/README.md) | [PNG](.agents/skills/cloud/gcp-infra/assets/workflow.png) / [draw.io](.agents/skills/cloud/gcp-infra/assets/workflow.drawio) |
| containers | [Container build review](.agents/skills/containers/docker-build/README.md) | [PNG](.agents/skills/containers/docker-build/assets/workflow.png) / [draw.io](.agents/skills/containers/docker-build/assets/workflow.drawio) |
| containers | [Docker readiness on a build agent](.agents/skills/containers/docker-setup/README.md) | [PNG](.agents/skills/containers/docker-setup/assets/workflow.png) / [draw.io](.agents/skills/containers/docker-setup/assets/workflow.drawio) |
| containers | [Kubernetes workload readiness](.agents/skills/containers/kubernetes-ops/README.md) | [PNG](.agents/skills/containers/kubernetes-ops/assets/workflow.png) / [draw.io](.agents/skills/containers/kubernetes-ops/assets/workflow.drawio) |
| frameworks | [JDK readiness](.agents/skills/frameworks/java/README.md) | [PNG](.agents/skills/frameworks/java/assets/workflow.png) / [draw.io](.agents/skills/frameworks/java/assets/workflow.drawio) |
| frameworks | [Python interpreter readiness](.agents/skills/frameworks/python/README.md) | [PNG](.agents/skills/frameworks/python/assets/workflow.png) / [draw.io](.agents/skills/frameworks/python/assets/workflow.drawio) |
| iac | [Review an Ansible rollout](.agents/skills/iac/ansible-config/README.md) | [PNG](.agents/skills/iac/ansible-config/assets/workflow.png) / [draw.io](.agents/skills/iac/ansible-config/assets/workflow.drawio) |
| iac | [Infrastructure review](.agents/skills/iac/terraform-opentofu/README.md) | [PNG](.agents/skills/iac/terraform-opentofu/assets/workflow.png) / [draw.io](.agents/skills/iac/terraform-opentofu/assets/workflow.drawio) |
| local | [Local development readiness](.agents/skills/local/local-dev-env/README.md) | [PNG](.agents/skills/local/local-dev-env/assets/workflow.png) / [draw.io](.agents/skills/local/local-dev-env/assets/workflow.drawio) |
| observability | [Service reliability review](.agents/skills/observability/monitoring-logging/README.md) | [PNG](.agents/skills/observability/monitoring-logging/assets/workflow.png) / [draw.io](.agents/skills/observability/monitoring-logging/assets/workflow.drawio) |
| onprem | [Linux host diagnostics](.agents/skills/onprem/linux-server-admin/README.md) | [PNG](.agents/skills/onprem/linux-server-admin/assets/workflow.png) / [draw.io](.agents/skills/onprem/linux-server-admin/assets/workflow.drawio) |
| onprem | [Host capacity planning](.agents/skills/onprem/onprem-provisioning/README.md) | [PNG](.agents/skills/onprem/onprem-provisioning/assets/workflow.png) / [draw.io](.agents/skills/onprem/onprem-provisioning/assets/workflow.drawio) |
| onprem | [VirtualBox recovery workflow](.agents/skills/onprem/virtualbox-operations/README.md) | [PNG](.agents/skills/onprem/virtualbox-operations/assets/workflow.png) / [draw.io](.agents/skills/onprem/virtualbox-operations/assets/workflow.drawio) |
| security | [Review existing scan reports](.agents/skills/security/infra-security-scanning/README.md) | [PNG](.agents/skills/security/infra-security-scanning/assets/workflow.png) / [draw.io](.agents/skills/security/infra-security-scanning/assets/workflow.drawio) |
| security | [Secret rotation readiness](.agents/skills/security/secrets-management/README.md) | [PNG](.agents/skills/security/secrets-management/assets/workflow.png) / [draw.io](.agents/skills/security/secrets-management/assets/workflow.drawio) |

---

[GPL v3 only](LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

## Connection progress

Interactive SSH launchers show progress while preparing the bundle, connecting,
uploading and waiting for the remote menu. Password and host-key prompts remain
under OpenSSH control. Slow operations show an animated indicator. Redirected
output stays quiet. Set SKILL_NO_SPINNER=1 to disable the indicator.

## Saved sign-in and expiration

The shared credential prompt displays the verified expiry date as
**Encrypted to YYYY-MM-DD**. Local reuse stops at the start of that day.
The default is one calendar month, with a maximum of one year. Choose **C**
for the calendar or enter YYYY-MM-DD. Expired or undated entries require
a fresh sign-in. **Unavailable** means the OS vault could not be opened.
Use the same OS account on the same machine where you saved the login.

Resume restores connection details. You still confirm the destination and approve changes.
Use the vault only with a trusted local OS account. Programs running as you can use
your saved credentials. Anyone with access to the same OS account can do so too.

### SSH on Linux and Windows targets

1. Choose the target and review the host, port and account. For a new host choose
   normal SSH first and compare the fingerprint with trusted inventory. Use normal SSH
   for aliases, proxies, MFA and keyboard-interactive prompts, or K/V for a login key.
2. For a known direct host, answer **Y** to save a password. Enter keeps normal SSH.
   The encrypted route uses Git for Windows OpenSSH in Program Files or /usr/bin/ssh,
   skips SSH configuration aliases and requires an existing trusted host key.
   Enter the password only at the hidden prompt. A temporary encrypted handoff to
   OpenSSH is removed when the session closes. A successful login is required to
   keep the new password. No password goes in a URL, command, log or target history.
3. Next time, Enter uses the saved login for that exact host, port and user across
   both skill collections. **O** uses normal SSH, **N** replaces, **F** removes
   that shared password and **X** cancels. **F** in target selection clears only
   the target preference. A sudo or provider MFA challenge can still appear.

### Choosing a date

**Enter** accepts one calendar month. **Y** chooses one calendar year, the maximum.
Type a future date as `YYYY-MM-DD` or choose **C** for the calendar. **P** and **N**
move by month. Enter a day number to select it. **B** goes back and **X** cancels
at the date prompt. Short months use the last valid day for presets.

Reuse stops at local midnight at the start of the selected date. Existing sessions
are unaffected. An expired entry or an older entry without a date requires a new
login. Replace or forget that entry. Local expiry does not revoke a password,
token or public key on its server. Set provider expiry separately and revoke lost
credentials there. An earlier provider deadline or revocation takes precedence.

### HTTPS, API and AI logins

After verification, type **SAVE** when offered to keep a token. Skip to use it
once. At the vault prompt, **U** reuses, **N** replaces after verification, **O**
uses one-time input and **F** forgets. The vault lives on the machine running the
login under `~/.local/state/skill-cli-vault`. It requires Windows user DPAPI or
Linux systemd-creds with user encryption. If unavailable, use normal SSH or
one-time sign-in. Never paste a password or token into AI, shell history or logs.

Cloud CLI sessions, Git Credential Manager accounts, SSH agent keys loaded elsewhere,
service provisioning passwords and server-side CI credentials keep their own lifetimes.
A successful connection check does not grant deployment or write permission.

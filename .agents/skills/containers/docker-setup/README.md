# Docker readiness on a build agent

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Docker readiness on a build agent workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Jenkins Docker SSH trust

**G** in Jenkins suggests settings from a unique job-named Jenkinsfile in
a sibling Git checkout. Confirm the exact deployment host. Choose **C** to verify later if unsure. **P** on the settings review compares
a previously verified workstation fingerprint. **LOCAL** at the fingerprint
prompt reads the daemon's Ed25519 public key only when it is also the
deployment server. Both options automate retrieval for a missing file.
With neither source, supply an independently verified fingerprint. A network
response alone never authorizes installation.

After **SUDO**, the wizard checks the Docker endpoint as the executor. It
does not inspect the executor's private SSH directory. Keep its permissions
unchanged. If a check stops, read the failing stage and path, correct the
cause, then enter **R** to retry on the same guided SSH connection. Enter
returns to Jenkins. Each retry verifies current state and renews approvals.
If Docker access fails, use Docker setup **A** to inspect the account and socket.


From Jenkins use **M** then **G**. After SSH target selection the wizard opens
automatically on Linux. Confirm all suggestions against the failed revision.
When the system file is missing, choose **F** for a single verified key,
**P** for an approved file, **H** for help or **B** to cancel. Opening Docker
setup independently also supports typing **FETCH** inside the K workflow.
Verify the fingerprint with the destination owner before requesting a key.
Use a trusted console on the destination to run
`ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub` for an Ed25519 key.
Do not use a fingerprint learned only from the network connection under repair.

Choose the actual Linux daemon host using **S** for SSH, **K** for an SSH login key or **L** when already on that host. In the Docker menu choose **K** for Jenkins bind checks. The two K choices belong to different screens.

- Enter the Jenkins executor OS user. Validate sudo only if authorized. The check uses the default local socket, verifies daemon identity and reports system file metadata. A personal known_hosts file is never copied. Stop if Jenkins uses another account, a remote endpoint, a containerized daemon or a custom context.
- Enter the verified hostname, deployment SSH destination as used by the job and an independently confirmed SHA256 host-key fingerprint. For nonstandard ports use `[host]:port`. For a missing file, use **FETCH** or provide an absolute path to the administrator-approved public known_hosts file on that Linux host. Verify every entry with the infrastructure owner. The tool verifies the selected destination only.
- **INSTALL hostname** authorizes creation of the missing system-wide file with root ownership and mode 0644. Existing files and links are never replaced. No service restart is requested. If install verification fails, inspect the destination before retrying. Coordinate rollback with the host owner. Remove only the unchanged file created by this run after confirming no other jobs depend on it.
- Supply the approved local image and effective container user. Review the command and type **SMOKE** for a disposable no-network, no-pull container. The image must contain /bin/sh. A pass confirms readable nonempty trust data inside the container. It does not attempt SSH, deploy code or authorize a rebuild.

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

## SSH sign-in and Tab completion

Use **S** (or **U**) for Linux with python3 and **W** for Windows with python.
Both require Python 3.10+ and an interactive SSH terminal. **K** (Linux) and
**V** (Windows) select an explicit private key. Each uses one SSH process for
hostname verification, transfer and execution. SSH password saving is optional on previously verified direct hosts. Use **B** for bootstrap or compatibility when Python is unavailable.
That option may open multiple connections. An SSH agent can avoid repeated prompts.
The native Python installer has its own connection flow.

Check the detected hostname against your inventory. **Tab** fills the displayed
value or completes a matching prefix. **Enter** confirms the filled value.
A blank hostname confirmation cancels before transfer. For ordinary saved
defaults, Enter accepts the default. The shared editor also offers Tab for
supported confirmation phrases. Passwords and tokens have no completion.
A server sudo prompt authorizes local administration separately from SSH.

In Jenkins guided Docker repair, **S**, **K** and resumed SSH automatically
use one Linux session. If the server lacks Python, use standalone Docker setup
to prepare it first. A new repair session authenticates again.

## Terminal coding assistant

[Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md).

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](../../common/README.md#terminal-coding-assistant).

## Walk through the task

1. Identify actual executor.
2. Discover CLI and engine.
3. Test local socket access.
4. Classify missing tool or denial.
5. Review install or service action.
6. Retest as the build account.

A working CLI and daemon do not prove that Jenkins can access the socket. Review privilege impact before changing groups.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For docker-setup, what evidence should I gather before I proceed from "Test local socket access" to "Classify missing tool or denial"? How can I verify the result of "Retest as the build account"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **docker-setup** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Test local socket access.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Retest as the build account.?, then choose **L** at the retrieval prompt. The graph in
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

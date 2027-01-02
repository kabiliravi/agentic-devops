# Linux host diagnostics

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Linux host diagnostics workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Webmin and Unix administration

Start this skill with `start.bat` or `bash start.sh`. Choose **L** on a workstation to use HTTPS directly. Choose **S** or **K** at target selection to run on an authorized Unix host with Python 3.10+ over SSH. The existing account and key setup options remain Linux-specific.

| Action menu | What it does |
| --- | --- |
| **H** | Show host identity, Webmin paths, listener settings and available tools. |
| **U** | Search inventory reports for accounts, group IDs, processes, storage, memory, networking, packages, timers and Webmin commands. Reports depend on installed Unix tools. |
| **T** | Test the dashboard with a TLS-verified GET without signing in. |
| **W** | Open the dashboard in a local browser. SSH sessions display the URL for the workstation. |
| **M** | Choose **I** for installed module metadata, **S** for suggested shortcuts or **M** for a custom module ID. Search with **S** and page with **N/P**. |
| **S** | Inspect, start, stop, restart or reload a systemd service. Enable and disable affect startup. Other managers have limited Webmin service support. |
| **K** | Create and read back a private configuration archive under `~/webmin-backups` or another private folder on the selected host. |

For example, choose **L**, **M**, **S**, search for **Scheduled jobs**, select the result and enter the approved HTTPS address. Use the public DNS name and proxy prefix when relevant. If a shortcut is unavailable, use **W** and check the signed-in account's module list. Webmin handles authentication and all specialized forms, including DNS, firewalls, servers, file management, hardware and clusters. This requires an existing [Webmin installation](https://webmin.com/download/). The [Webmin CLI](https://webmin.com/docs/reference/webmin-command-line/) is optional. Never put credentials in a URL.

Service changes use root or already authorized noninteractive sudo. Keep independent console access. Review the exact service and confirm a recovery plan. A successful state check still needs an application health test. If interrupted, return to **S** and inspect the actual state before clearing the marker. Undo startup changes separately from runtime changes.

Archives contain sensitive data in unencrypted form. Use encrypted storage outside Git, protect the private folder and test recovery separately. Links and special files stop archiving. This excludes databases and application data. Browser changes happen outside CLI history. Check Webmin's action log and verify the result there.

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

## Prepare a deployment service account

In Jenkins choose **J**, the failed Pipeline, then **B** for missing credential repair. At the deployment key menu choose **L**. For standalone setup choose **A** at the first Linux Server Administration menu. Enter the destination host and port, then accept `runsys-worker-sa` or specify your service account. Confirm the application slug for RunSys or enter `-` for account only.

Use an **existing administrator on the destination** with SSH and sudo. Verify the host fingerprint. Review CREATE before proceeding. The shared helper requires Linux, Python 3, useradd and Bash. It creates a home and a password-locked account without sudo grants. RunSys mode checks for conflicting system services, prepares new application and log directories, and uses loginctl to keep user services available. Existing unmanaged accounts, system units or incompatible permissions require administrator review. Rerun after resolving conflicts. Partial changes may remain.

Jenkins resumes key selection for the new account. Choose **G** to create a dedicated key or **I** to test a recognized one. Use the existing administrator when installing the public key. Review TEST and STORE separately. Verify the Pipeline SSH username and trusted host keys on the build agent before release. No application is deployed by account setup.

## SSH access without deployment

![Account and key workflow](assets/ssh-access.png) | [Editable diagram](assets/ssh-access.drawio)

1. For Jenkins deployments, start in Jenkins diagnostics **J**, select the job, then **S** or **W** for source and **B** to repair missing credentials. Jenkins owns key selection, generation, credential storage and the agent probe. No preliminary Linux setup is needed.
2. For independent account maintenance only, choose **E** in Linux Server Administration on the workstation. Select **A** to authorize an existing key or **T** to test it without changing access.
3. Enter the host, account, port and existing private key path. Verify host fingerprints independently. Approve AUTHORIZE only for the intended account. Only the public key is appended.
4. Approve TEST to check noninteractive SSH. This menu never generates a key or asks for a deployment credential ID.

The trusted workstation retains the unencrypted private key outside Git. Limit access to its owner. Only the public key belongs in the destination account's `~/.ssh/authorized_keys`. The server host key identifies the server separately. Any SSH account with shell access and a writable home can enroll itself if server policy allows public keys. A different operator needs sudo permission as the target account. To revoke access, remove the matching public key line and retire the Jenkins credential after checking dependent jobs.

## Walk through the task

1. Confirm target machine.
2. Inspect disk use.
3. Review memory headroom.
4. Select a systemd unit.
5. Read unit state.
6. Investigate failures before restart.

Use timestamps and service logs to separate a resource constraint from a process failure.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For linux-server-admin, what evidence should I gather before I proceed from "Review memory headroom" to "Select a systemd unit"? How can I verify the result of "Investigate failures before restart"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **linux-server-admin** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Review memory headroom.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Investigate failures before restart.?, then choose **L** at the retrieval prompt. The graph in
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

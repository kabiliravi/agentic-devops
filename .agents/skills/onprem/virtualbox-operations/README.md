# VirtualBox Operations

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

Start from the skill directory on the physical host, inside a VM or on a trusted workstation. The same launcher handles local setup, diagnostics and next steps. Only the host role manages VMs. The existing Debian service names, configuration markers and backup format remain compatible.

## Guided review and run history

**7** reviews a local role, **8** lists menu selections and **9** opens the latest. **H** retains searchable job history and resume. **Z** opens session logs.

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

## Open the menu

Download the packaged skill and extract it locally, or use an existing checkout. A downloaded copy can clone the repository from the menu, so Git is optional for the first run.

| Terminal | Launch command |
| --- | --- |
| macOS, Linux or BSD shell | `sh start.sh` or `sh start.sh` if extraction removed execute permissions |
| Windows PowerShell or PowerShell 7 | `.\start.bat` or `.\start.ps1` where permitted |
| Windows Command Prompt | `start.bat` |

Run `.\start.bat` even when PowerShell script execution is restricted. It starts installed Python directly. The earlier `start.cmd` forwards to it. If Python is missing, the launcher tries PowerShell setup. Where blocked, install an approved Python 3.8+ with TLS on PATH and reopen the terminal. No Bash or execution policy change is required.

### Terminal display and progress

Start with `sh start.sh` on Unix or `.\start.bat` on Windows. Supported interactive terminals use bold headings and menu keys. Icons appear on UTF-8 consoles. The words and numbers carry the same meaning when styling is off. Font weight and glyph appearance depend on the terminal. Italics are unnecessary.

| Example | Meaning |
| --- | --- |
| 🖥 **VirtualBox Operations** | Cyan headings and numbered choices identify the current menu. |
| ➜ **Choose step** | The launcher is waiting for input. Read the entire prompt before entering a confirmation. |
| ⚠ **Review** | Yellow highlights a warning, unresolved condition or approval request. |
| ❌ **Stopped** | Red flags a failure. Recheck the guest and any partial output before retrying. |
| ✅ **Verified** | Green marks a reported check. Check application health separately after a restart. |
| 💾 **Writing offline VM archive** | A spinner and elapsed seconds show an active operation with no reliable completion estimate. |

Menu rows show a key, an emoji and a label. For example, **17 🔐** opens session recovery and **18 ⚡** opens guarded power actions on Debian. **🔹** marks selectable items such as VM names or partitions. Select by typing the displayed number or letter. **🔙** returns to the previous menu and **🚪** exits.

In interactive Python prompts with GNU Readline, use Left and Right to move, Backspace to erase the previous character, Delete to erase the next character and Ctrl+U to clear back to the start. These keys also work while Debian diagnostics write a report. Automatic input history is disabled.

ISO downloads update a percentage bar in place with downloaded and total megabytes underneath (1 MB = 1,000,000 bytes). When the server omits the file size, only the downloaded amount is known. Plain output and reduced motion show a single transfer summary. Wait for `Verified` before using the ISO. Reaching 100% means the bytes arrived.

The installer shows numbered stages and leaves interactive package manager prompts visible. Tools such as Git and package managers control their own output. Silent operations such as archive creation, comparison, restore, diagnostics and VM power transitions show a spinner after a short delay. SHA-256 file checks show the percentage of bytes read, with a bar when the terminal is wide enough. A complete read still needs a matching digest. Closing a terminal during an operation can interrupt it.

Use one of these commands from the skill directory for a single run.

```sh
sh start.sh
VBOX_ASCII=1 sh start.sh
VBOX_NO_SPINNER=1 sh start.sh
VBOX_PLAIN=1 sh start.sh
```

- `VBOX_ASCII=1` replaces launcher icons and Unicode animation with ASCII equivalents or omits them. It preserves colors and original names.
- `VBOX_NO_SPINNER=1` disables animated progress and leaves static stage labels.
- `VBOX_PLAIN=1`, a nonempty `NO_COLOR` or `TERM=dumb` disables launcher styling and motion. If your shell exports `NO_COLOR`, use `NO_COLOR= sh start.sh` to try styling for one run.
- In PowerShell set the matching variable, for example `$env:VBOX_PLAIN = '1'`, then run `.\start.bat`. Use `Remove-Item Env:VBOX_PLAIN` to clear that setting.

Redirected output and saved diagnostic reports omit launcher styling. Remote JSON, archive data and checksum manifests stay machine-readable. Password prompts, confirmation phrases and operation approvals are unchanged. The console tests use simulated streams and a Linux pseudo-terminal. Windows console and installer behavior still need a native check.

### First run and missing tools

The [Unix bootstrap](start.sh) and [PowerShell bootstrap](start.ps1) check for Python 3.8 or later with TLS support before invoking Python. If that fails, choose **1** for guided installation, **2** to check again, **3** for help or **0** to exit. Review the source and proposed installation, then type `INSTALL` only on the intended machine. Setup checks the interpreter again.

- Linux and BSD use a recognized local package manager. A system installation can require sudo, doas or administrator access. The launcher never adds package repositories.
- macOS uses an available Homebrew installation or a signed [Python.org installer](https://www.python.org/downloads/release/python-31317/) with a pinned SHA-256. The installer is system-wide. On a fresh Mac the launcher skips the Apple developer tools stub.
- Windows uses a per-user [Python.org installer](https://www.python.org/downloads/release/python-31317/) for the detected CPU. It checks SHA-256 and Authenticode before installation. Legacy Windows without a supported bootstrap requires a previously provisioned interpreter. Setup never downloads an obsolete Python release automatically.

Choose **T** at any main menu to inspect tools on the local machine. Within a role the list focuses on that role. Choose a missing item by number to see the official source, the package command if available and any administrator requirements. Type the displayed `INSTALL <tool>` phrase to authorize one installation. Installation can request additional approval from the operating system or package manager. The launcher checks again and returns to the menu. Press Enter to decline or return. Optional database clients are offered when you actually request the database check.

Windows uses [WinGet](https://learn.microsoft.com/windows/package-manager/winget/install) for Git and VirtualBox and the native Windows OpenSSH Client capability where supported. For vendor-only packages, missing package managers and unsupported environments the menu supplies guidance and a recheck. It never silently installs a database server, changes host keys, accepts a license, upgrades an existing hypervisor, loads drivers on its own or reboots. Packages can change dependencies, drivers and networking. Use your system package history and approved recovery procedure to undo changes. A detected executable alone does not establish driver, account, database profile or OS compatibility.

### Choose where you are running

| Main option | Select this on | Guided next steps |
| --- | --- | --- |
| **1** | Physical host as the VM owner | Inventory, creation, headless start, ACPI stop, backup, rehearsal and guarded retirement. Debian-specific service actions require the appropriate login. |
| **2** | Inside the guest VM | OS, space, CPU, local listeners and optional service checks |
| **3** | Trusted client, including a Mac without VirtualBox | Choose **2** for full host, guest and application diagnostics, **3** for full application health checks, **4** for guest availability or **5** for portable self-tests. |
| **4** | Workstation managing a remote physical server | [SSH launcher and SCP transfers](#remote-physical-host-over-ssh-and-scp) |
| **5** | Workstation checking a Linux guest | [Remote Linux health checks](#remote-linux-health-checks) |
| **T** | Any machine | Check local software and get guided installation help |
| **G** | Any machine | Clone, review status, update or explicitly publish a checkout |
| **B** | Inside a role menu | Return to role selection |
| **R** | When an incomplete checkpoint exists | Reopen the step after rechecking current state |
| **0** | Main menu or role | Exit and retain progress |

### Editable defaults

The launcher shares [prompt defaults](scripts/prompt_defaults.py) across helpers for the current session. Press **Enter** to accept a value in brackets, type a replacement or enter **-** to cancel a field marked that way. Numbered menus use the displayed navigation keys. Follow the prompt when no suggestion appears.

- The physical host comes from the running system. Where available, the launcher also lists local IPv4 addresses. A different host requires **4** at the main menu.
- The launcher suggests a VirtualBox owner from registered settings files or the owning directory when a root session saved the file. Review the actual account. Repeated VM selections follow the UUID even when the list order changes.
- The guest address comes from an earlier selection, VirtualBox Guest Additions or a unique matching MAC in the Linux neighbor cache. No subnet scan runs. With multiple interfaces, verify which address is reachable from the current machine.
- A guest login can come from the current session, one reported logged-in user or the non-root settings owner. These are suggestions. The guest hostname can differ from the VM name. Confirm SSH trust and identity before making changes.
- Defaults persist in the user?s private skill state directory, scoped to the physical hostname and relevant VM or endpoint. Press F in the main role menu to clear saved role and input hints. Long-lived checkpoints remain separate. Passwords, private keys, backup decisions, power actions and approvals are never prompt defaults.

### Remote physical host over SSH and SCP

On the workstation run `sh start.sh` or `.\start.bat` and select **4** from the first menu. Supply a trusted OpenSSH alias or `user@host` for the physical server. Verify the displayed hostname, login and addresses. The remote machine needs a Unix shell and VirtualBox, plus the normal prerequisites for each operation. Use OpenSSH with a verified host key and SCP with SFTP support for transfers.

| Option | Operation |
| --- | --- |
| 1 🔍 | Show hostname, SSH login and VirtualBox registered and running lists for that account |
| 2 🖥️ | Run the remote host menu in an existing skill directory. Accept the suggested path or supply the correct path |
| 3 📦 | Upload the local launcher, scripts and templates into a fresh private remote directory. Choose 2 to launch the copy |
| 4 📤 | Send one local file into a new private directory in the remote home |
| 5 📥 | Fetch one remote file, such as a health report, into a fresh local directory |
| 6 📊 | [Check the Linux physical host over SSH or SCP](#remote-linux-health-checks) |
| B 🔙 | Select another physical server |
| M 🏠 | Return to the local main menu |

The [remote menu](scripts/remote_host.py) requires an explicit target-specific phrase before launching or transferring. It uses strict SSH host key checking and disables agent forwarding. SSH handles passwords. Each connection can prompt again. The login needs the privileges for the selected operation. The launcher never silently elevates privileges. Debian administrator workflows still require the normal host administrator login.

Use simple absolute or home-relative remote paths without spaces, shell expressions or parent traversal. The default skill path is `projects/agentic-devops/.agents/skills/onprem/virtualbox-operations` relative to the SSH account's home. The runtime copy is separate from Git and omits VM data, logs and local session files. Review the local scripts before uploading. Uploaded files remain on the server. Exit the remote launcher with **0** to return to the workstation. If connectivity drops during a change, check the server's actual state before retrying.

### Remote Linux health checks

From the workstation launch `sh start.sh`. Choose **5** for a guest or **4 → enter server → 6** for a physical host. Enter a trusted SSH alias or `user@host`. Check the displayed hostname, addresses and login before continuing. Both paths require a verified SSH host key and Linux with Python 3. SSH handles authentication. No sudo access is required.

| Action | What happens |
| --- | --- |
| 1 📊 | Type `RUN <target>` to stream the sampler through SSH without installing a file. |
| 2 📦 | Type `UPLOAD <target>` to copy only `health_probe.py` via SCP into a new private `~/vbox-transfer.XXXXXXXXXX/` directory. Type `RUN <target>` to check and execute it or press Enter to keep the copy for later. |
| 3 🔄 | Accept the suggested path for this session or enter the printed path relative to the remote home, without `~/`. Confirm the run. |
| B 🔙 / M 🏠 | Return to the parent menu or the workstation main menu. |

Replace `<target>` with the exact SSH destination. Copies need SCP with SFTP support and GNU `sha256sum` for verified runs. The menu compares the remote script with the local script before execution. If versions differ, upload a fresh copy. To clean up, remove only the uploaded file and its empty transfer directory. The printed standalone Python command runs directly on the target and prints a text summary without the launcher's checksum check.

The launcher samples CPU, memory, disk I/O and network counters over five seconds and tests TCP connections to port 22 on the target's loopback interface. This latency excludes the path from your workstation. Host mode also counts registered and running VMs visible to the SSH login when VBoxManage is available. Review incomplete checks and open the private HTML report under `~/vbox-health-*/` on the workstation.

The remote menu checks the SSH hostname and login again at execution. You select the role. For VM identity verification against a VirtualBox UUID or configured MAC, use **1 → 11 → select VM → 3** on the physical host.

### Repository menu

Choose **G** and select **1** to clone `kabiliravi/agentic-devops` over HTTPS or SSH into a new `agentic-devops` folder under your home directory. Confirm with `CLONE`. Existing folders are preserved. Start the launcher inside that checkout to use its code. If the published revision predates this menu, keep using your downloaded package.

Option **2** shows status, change summaries and whitespace checks. Option **3** offers a fast-forward update only on a clean main checkout and exits after updating. Option **4** lists the proposed skill, documentation and workflow paths, checks for pre-staged work and asks separately before staging, committing, fetching and publishing. Review the filenames and all outgoing commits before approval. A declined commit can leave staged changes. Publication affects the GitHub main branch. No force push, branch reset or automatic merge is performed. Use a reviewed revert commit if a published change must be undone.

### One run from the trusted client

1. Select **3**, then **2**. Type `LOGIN` to allow OpenSSH to prompt in your terminal or press Enter for existing SSH keys. Approve the probes with `DIAGNOSE`. Supply your trusted host and guest SSH aliases or `user@host` values. Use the registered VM owner's account on the host. Accept the default remote Python command or select the available remote interpreter. Empty targets skip that endpoint.
2. The launcher streams a [read-only probe](scripts/diagnosis.py) to each approved SSH endpoint. The host reports inventory and running UUIDs. The guest reports disk capacity, process timing and loopback listeners. Remote tools are never installed over SSH. When remote Python is missing, run the same launcher on that machine to open its local setup.
3. Type `CHECK` for the [application probes](#check-application-health-after-a-restart). For each URL, optionally supply public success text. Press Enter on an empty target to finish a category. SSH trust and client profiles are established through your normal onboarding process. Revisit skipped and failed checks in the menu.
4. Follow the next-step guidance. Use **B** to change roles when appropriate. Run the host and guest roles on the actual machines. A new menu choice does not change the machine you are logged in to.

### Menu navigation

Start a new session at the role menu. Follow the path at the top of the current screen. When continuing, use the prompt already on screen. For instance, at **Physical host → Choose step**, enter **16** for resources. At **Choose operation**, enter **1** for CPUs. At **New total vCPUs**, enter the desired total.

| Key | When displayed |
| --- | --- |
| 🔙 **B** | Return to the parent menu. In option 11 use uppercase **B**. Lowercase **b** opens boot service setup. |
| 🏠 **M** | Go directly to the main role menu. |
| 🔄 **R** | At the main menu, return to the last role in this session. Within a role, reopen a paused or incomplete step with fresh prompts. |

In option 16, **B** at the CPU count or backup decision discards the proposed change and keeps the selected VM open at the resource menu. **M** discards the unsubmitted plan. Use the specific instructions at credentials, approvals and active operations. Navigation cannot undo a change. The checkpoint remembers the step, not an approval or a partially entered form.

### Job history and saved drafts

Choose **H Job history** at the main menu for all roles or inside a role for that role only. The [history manager](scripts/job_history.py) records explicit host, guest and trusted-client steps. A successful step means the requested tool completed. An installer launch still needs a guest readiness check. The standalone numbered scripts, setup, Git and remote transfer menus do not produce individual job records.

| Key | Action |
| --- | --- |
| **U** | Show unfinished jobs, including paused and interrupted steps. This is the initial view. |
| **F**, **S**, **X** | Show finished steps, successes only or failures only. |
| **A** | Show all statuses in the current scope. |
| **/** | Search by name, date, operation, UUID or draft setting. Enter an empty search to clear it. |
| **N**, **P** | Move between pages of eight matches. |
| **1-8** | Open a record. Choose **R** to resume when available or **D** to delete this entry. |
| **D** in the list | Delete all matches across pages, respecting the current role, search and status filters. |
| **B**, **M** | Return to the previous menu or main menu. |

To clear all unfinished jobs, start at the main menu and choose **H**, **U**, then **D** with an empty search. To clear the entire job history choose **H**, **A**, then **D** with an empty search. Review the count. Both single and bulk deletions require `DELETE` followed by `ERASE` and the displayed count. Enter cancels. Deletion permanently removes the selected JSON records only. VM files, downloaded images, backups and the separate role checkpoint remain. Close other launcher sessions first.

The launcher stores one plaintext JSON file per job under `~/.virtualbox-operations/` (`$HOME\.virtualbox-operations` in PowerShell). Keep this user directory private. Records may contain local paths, guest names, login names, media digests, VM identifiers, resource settings, timestamps and the last stage. Passwords, approval phrases, raw command output and session credentials are excluded. Keep sensitive values out of ordinary text fields.

For an interrupted creation, select the draft and choose **R**. Confirm the physical host again. Accept the saved profile, name, provisioning method and media with Enter, or edit the defaults. The launcher rechecks the media digest and requests fresh network and creation approvals. Enter fresh passwords. An invalid resource value repeats that field. Matching guest and administrator passwords repeat only the administrator prompt. Use uppercase **B** or **M** at editable setup fields. At a hidden password prompt use an empty first entry to pause. Ctrl+C stops the launcher and leaves the job unfinished.

Resuming an unfinished job updates its record. Retrying a failed job creates a separate attempt. Other operations reopen the relevant tool and require fresh target selection. Downloads restart if no complete verified file is present. After registration has been attempted, inspect the recorded UUID and folder before taking any recovery action. The launcher will not repeat creation from that draft.

At a prompt such as `STOP <vm-uuid>`, type `STOP` and press Tab in an interactive Windows console or a Unix terminal with Python readline. For a multiword action type the full action first. Check the completed UUID and any additional required words before pressing Enter. Tab never submits the command. Full manual entry remains available.

### Checkpoints and recovery

The [launcher](scripts/workflow.py) saves a small JSON file under `~/.agentic-devops/virtualbox-operations/` for each role. Windows uses the current account's home. Files contain a machine fingerprint, workflow step, checkpoint status, section and checksum. Keep the folder private. No passwords, target URLs, approvals or commands are saved. A checksum detects accidental corruption. It is not a signature.

Reopen the same role on the same machine as the same account. The launcher rechecks local state every time. Use `R` to revisit an interrupted or incomplete step. Health prompts can resume at a category with `RESUME`. Earlier categories count as skipped until retested. Remote probes run afresh. After a crash during a mutating action, inspect the VM and retained files before retrying. The launcher returns to the relevant tool with fresh target selection and authorization. It never resumes a half-written file, replays an approval or silently restarts a guest. A missing, stale or damaged checkpoint triggers fresh diagnostics. Direct numbered scripts are still available outside this checkpoint wrapper.

### Platform and role boundaries

| Platform | Trusted client and guest | Physical host |
| --- | --- | --- |
| Debian, Ubuntu, Mint, Kali and derivatives | Portable menu | Portable CLI, plus Debian helpers when the listed Debian prerequisites exist |
| Fedora, RHEL, CentOS Stream, Rocky, AlmaLinux, Oracle Linux, openSUSE and other Linux | Portable menu | Portable CLI where supported drivers and VirtualBox are installed |
| macOS Intel and Apple silicon | Portable menu | Detects the VirtualBox application CLI. Arm requires matching guest architecture. |
| Windows 10, 11 and Windows Server | Command Prompt launcher | Installed compatible VirtualBox CLI and host drivers required |
| Windows 7, 8 and 8.1 | Legacy compatibility path with compatible Python and SSH tools | No current VirtualBox host support promised. Use a supported remote host. |
| FreeBSD, NetBSD, OpenBSD, DragonFly and other Unix systems | Portable menu with Python and SSH | Local host functions depend on a working compatible port. Otherwise use client mode. |

Portable code targets Python 3.8+ and the standard library. Prefer a maintained Python. [Python's Windows notes](https://docs.python.org/3.9/using/windows.html) identify Python 3.8 as the legacy Windows 7 option. Both are obsolete. Avoid deploying them for new production services. The launcher cannot supply missing drivers, SSH keys, Git, Python or database clients. Native desktop and BSD platform testing is pending. See [Oracle's platform matrix and Arm limitations](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/installation.html) before selecting a host. Selecting a guest profile does not install support on the host.

See [Debian guest management by host](references/hosts.md) for native inventory, offline edits and recovery. Choose **1 then 9** for portable settings or **1 then 19** with the Debian extensions. On the host, **10** runs portable tests without Debian extensions. With the extensions, **20** runs the Debian suite and **21** runs portable tests.

### Create a VM without a desktop

Open the physical host menu as the intended VM owner. Select **Create a headless VM**. The [portable controller](scripts/portable_vm.py) uses the [VirtualBox 7.2 command line](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/vboxmanage.html). Select a guest family, distribution and compatible profile advertised by the installed CLI. If a Debian derivative is missing, consider the standard Debian profile for matching architecture. Check compatibility with the actual installation media.

If you saw `No compatible OS profiles advertised by this CLI`, close the old launcher and start the updated copy. The picker reads both the separate `ID` and `Description` fields and the combined `ID / Description` output verified with VirtualBox 7.2.22 on Windows. If the error persists, check `VBoxManage list ostypes` as the VM owner and confirm the host architecture. A failure at profile selection occurs before registration.

#### Find and verify a guest ISO

Restart the launcher after updating. On Windows use `.\start.bat`. Choose **1 Physical host**, **3 Create a headless VM**, confirm the host, then select the family and distribution. Choose **1 Find versions online** or **2 Use local ISO or VDI**. Online lookup contacts only the selected distribution's index and mirrors. The [media picker](scripts/install_media.py) reads the available versions at runtime. Enter accepts a numbered default. Review release support and architecture before proceeding.

| Distribution | Preferred media or fallback |
| --- | --- |
| Debian | Current stable netinst, then archived point releases from major version 11 onward |
| Ubuntu | Latest listed LTS Server first, then other listed releases and desktop media where available |
| Fedora, CentOS Stream, Rocky, AlmaLinux, Kali, openSUSE | Server netinst, boot, minimal or network installer where listed |
| Linux Mint, MX Linux, Raspberry Pi OS, Arch | Xfce, PC or standard ISO from the listed mirror. Raspberry Pi board images are incompatible. |
| FreeBSD, NetBSD, OpenBSD, DragonFly | Boot-only, CD or release ISO. Verify unattended support separately. |
| Oracle Linux, DragonFly | Provide a trusted SHA-256 manually if the index has no matching supported manifest. |
| Windows, Red Hat Enterprise Linux, Pop!_OS | Review the publisher page and supply licensed or verified local media. Listed mentions do not guarantee downloads. Older Windows releases may be unavailable. |
| Other Linux | Supply trusted local media and confirm the OS profile. |

Select the matching VirtualBox profile. For **Debian** on x86-64 use **Debian_64**. Choose **Download and verify only** to stop before creation, or continue with unattended installation. Enter an absolute download directory such as `D:\ISOs`. The default is the Downloads directory under your home. The parent directory must exist and the target filesystem must support hard links, for example NTFS. Confirm with `DOWNLOAD`. A matching existing ISO is reused. A conflicting file stops the workflow. HTTPS checksum comparison does not verify a publisher signature. Check the signed manifest independently when available.

#### Configure and install

On x86, VirtualBox detection runs before creation. Use a prepared self-installing ISO or trusted bootable VDI when the distribution needs its own answer file. Arm hosts support verified downloads where offered, then local prepared media or a VDI. Ordinary interactive media alone cannot complete a headless installation. The local ISO path accepts an independently obtained digest. Do not proceed with unverified media.

| Suggested settings | vCPUs | RAM MiB | Dynamic disk GiB |
| --- | ---: | ---: | ---: |
| Debian, Arch and BSD | 2 | 2048 | 32 |
| Windows | 2 | 8192 | 100 |
| Other listed systems | 2 | 4096 | 64 |

These are editable starting points. Check guest minimums, host headroom, disk space and licensing. Allow outbound networking with `NAT` for netinstall. No inbound ports are forwarded. For Debian, the default VM name is `debian-vm`, hostname is `debian-vm.localdomain` and login is `vmuser`. Enter distinct temporary user and root or administrator passwords twice at the hidden prompts. No password defaults are provided. Setting root credentials can enable root login in the guest. Use a private temporary directory. The helper removes its temporary administrator password file on normal exit. Installer-generated media may retain credentials. Protect the VM directory and rotate both passwords after installation.

Review the UUID, disk, network and account. Type `CREATE` followed by the exact VM name to create the VM. VirtualBox performs an unattended dry run on this new registration. Only `INSTALL` starts the headless installer. Declining leaves the new VM powered off. A failed preview can also leave files. Recheck the UUID and disk before recovery. Keep the ISO until installation finishes and the drive is detached. Remove only approved, unreferenced downloads. Test the wizard in a disposable lab before relying on an installer combination.

After confirmation, new machines use a fresh folder under `~/Agentic-VMs/`. The installer or guest runs headless in the background. A successful launch only verifies the request. Check readiness from the guest and trusted client. If creation is interrupted, inspect the registration and files before retrying. Preserve any partial folder until its contents and ownership have been reviewed. A partially created VM may require administrator recovery. No automatic deletion occurs.

### Back up, recover or retire a portable VM

1. Inspect the target by UUID. Confirm exclusive control, available recovery access and a maintenance window. Choose graceful ACPI stop when needed. A timeout never triggers forced power-off.
2. For a dedicated offline VM with ordinary local VDI disks, choose **Portable offline ZIP backup**. Select an existing private directory on a different filesystem. Confirm physical disk separation independently for virtual, network or RAID storage. The helper uses unencrypted ZIP64, compares file contents and records SHA-256. Do not use shared storage or snapshots. Protect the archive and retain an independent copy.
3. Choose **Portable ZIP restore rehearsal** to verify the digest and extract into a new `~/Agentic-Rehearsals/` folder. Estimates use logical sizes. Compare files, then test copies on a separate isolated host. Never register an unchanged duplicate alongside the source. The separate Debian tar format uses menu tools 006 and 007. Keep backups from both formats separate.
4. Choose **Delete registration, destroy to quarantine, purge or recover** only for VMs created in the managed directory. Delete unregisters and keeps files. Destroy unregisters and moves the dedicated directory into quarantine. Recover can rename it back and register it without booting. Purge permanently removes the verified quarantined files. This is logical deletion, not a secure erase. Backups remain separate.
5. Retirement requires an unchanged portable archive on separate storage, a successful restore attestation and the action-specific UUID phrase. If any content changed, stop and review. Never retire a VM with another registration, external dependencies or an autostart service. No retirement operation runs automatically. If interrupted, check the owner inventory and quarantine before retrying. After purge the backup is the recovery path.

## Existing Debian maintenance workflow

Choose **Physical host** in the launcher for the Debian actions below. The numbered command examples document the underlying helper scripts for maintenance and compatibility. The role menu opens them for you. Use the VM owner for owner diagnostics and the host administrator for the managed service, backup, rehearsal and KVM tools.

For maintenance, start with [a VM backup on a separate disk](#back-up-a-vm-to-another-disk).

In the Debian owner diagnostics submenu start with **action 1** on the physical host while the guest is running slowly. This checks the host network adapter and VirtualBox timing logs. Run **action 2** next to compare SSH through the bridge with SSH inside the guest. Both checks leave VM settings unchanged.

## VM health dashboard

From the physical Debian host run `sh start.sh` → **1 Physical host → 11 VM health dashboard**. Confirm the hostname, select the VM and choose **3 📈 VM health dashboard**. Choose one check per run.

| Key | Check | Measurements |
| --- | --- | --- |
| 1 📊 | All checks | All guest checks below, then host counters alongside latency tests |
| 2 🌐 | Network | Receive and transmit Mbit/s, errors and drops per second by interface |
| 3 ⏱️ | Latency | TCP connect, SSH greeting after connect and optional ICMP round trips in milliseconds |
| 4 💽 | Disk I/O | Read and write MiB/s, IOPS, request wait in ms, device busy time and root filesystem space |
| 5 📈 | CPU | Online CPUs, aggregate busy time, I/O wait and steal percentages |
| 6 🧠 | Memory | RAM usage, available and total GiB, swap use and capacity |
| 0 🔙 | Cancel | Leave without sampling |

The VM must be running under its settings owner. A root login with a second registration checks the owner's inventory. If the guest is off, use **17** to verify its state. Diagnostics never start it and require no pending trial.

Enter the Linux guest SSH login as `user@IPv4` on port 22. The account running the launcher needs a verified SSH host key. Enter passwords only at SSH prompts. The [sampler](scripts/health_probe.py) uses guest Python 3 and Linux counters without sudo, installation or a disk write benchmark. It checks the DMI UUID in either SMBIOS byte order. When DMI is inaccessible it compares a configured NIC MAC with guest interfaces. A MAC match supplements SSH host key verification.

The [dashboard](scripts/vm_health.py) prints trends and saves a private, self-contained `.health.html` file beside the log under `$XDG_STATE_HOME/vbox-repair/<UUID>/` or `~/.local/state/vbox-repair/<UUID>/`. Open the printed path in a browser or transfer the file privately to a workstation. Hover over graphs to see samples. Reports contain machine identifiers.

- The guest sample covers five one-second intervals. Host values follow the guest sample and include other workloads. Host root filesystem space may differ from the VM storage volume.
- Percentages use a fixed scale. Other charts scale to each row's peak. Compare numbers across rows. Disk wait averages only active intervals. Idle disks have no latency observation.
- Latency uses five new TCP connections to the guest SSH port without additional logins. Missing ICMP replies may indicate filtering. The SSH greeting excludes authentication. Use action **2** in the parent menu for a guest loopback comparison.
- For hosted application checks use **Trusted client → 4**.

## One run after a manual CPU change

Use [the owner-aware launcher](scripts/002-auto.sh) on the Debian host when the VM was edited in another user's GUI or when you want to automate a trial. Start a host administrator shell.

```bash
sudo -i
```

In the root shell, run the following command from the repository root.

```bash
./.agents/skills/onprem/virtualbox-operations/scripts/002-auto.sh
```

1. Confirm the physical hostname, enter the Linux account that saved the settings, and select the VM by UUID. This account is independent of the guest SSH login. The controller checks both the selected and root registries. It runs VirtualBox under the selected account and keeps administrative work in the root shell.
2. Compare the saved, previous and live vCPU counts. Press Enter for audit only, or choose `t` and enter the expected vCPU count. If it already matches, the launcher leaves it alone. If higher, it offers a backed-up reduction. An increase is never automatic. The previous XML is historical evidence only.
3. Approve any necessary clean shutdown, edit and headless start separately. A running VM with the correct CPU count stays running. Confirm `START` to boot a stopped guest. After the bridge sample, wait for guest boot before accepting the SSH comparison.
4. Confirm application performance from your normal client. Decline acceptance if unsure. Use `v` later to repeat verification. Only accept a script-managed trial with `KEEP` after testing. Select automatic startup only if you want it. Systemd runs the VM under the selected UID. The default skips installation.
5. On separate runs use `s` for shutdown, `n` for a VirtIO trial, `r` for rollback of a script-managed change or `d` to disable future boot. Manual edits have no automatic rollback record. Keep the original backup. An aborted trial may leave the guest off.

If the state is `aborted`, the launcher offers a separate recovery prompt before the ordinary menu. Confirm the selected owner, saved CPU count, console access and a usable disk backup. Type `RECOVER` to check for active processes, a busy disk or conflicting service, save a private XML copy, and request a single headless start. The guest may replay filesystem journals. This path never discards saved state, changes adapters or enables boot services. If startup fails, inspect the latest VirtualBox log before retrying. Once healthy, use `v` to finish verification.

This workflow assumes the standard per-user VirtualBox registry and a file-backed VM. It requires runuser and fuser on the host. Close stale GUI sessions before making changes. Never run the same UUID from two accounts. An owner, file, device, disk-use or state conflict stops the operation. No registration, permissions, kernel modules or IP addresses are changed automatically. Use this launcher consistently for non-root guests. Reports are kept in the administrator's state directory.

## Protect a VM disk without stopping the guest

Run `./scripts/002-auto.sh` from a host administrator terminal. Select the account that owns the VM and confirm the UUID. Choose `p` to see a preview. Press Enter for an audit only. After confirming a usable backup and checking that no other accounts need access, choose one of these actions.

| Confirmation | Effect |
| --- | --- |
| `DISK` | Set the attached private VDI files to 0600. Only the owner and privileged processes retain normal access. |
| `PRIVATE` | Also set the VM's dedicated directory to 0700. Other users may lose access to all files below it. |

The [permissions helper](scripts/permissions.py) only changes modes. It does not recursively modify files, edit ACLs, change ownership or stop the VM. It checks for ordinary local VDI attachments in the configuration directory and rejects mismatches, symlinks, hard links and extended ACLs. Access through existing open handles can continue. Keep shared disks and backup workflows outside this operation.

The tool records the old modes under the VM's private state directory and verifies the result. Repeat `p` to inspect the modes. To undo a change, run the same launcher and select `u`. Review the previous modes carefully before typing `RESTORE`. This may restore public disk access. The tool refuses rollback if file identity or permissions have changed.

## Run from the terminal

Use the Linux account that registered the VM. VirtualBox keeps a separate inventory for each user. You need Bash, Python 3.9 or later, VirtualBox 7.x and iproute2 on the host.

From the repository root, run the following commands.

```bash
cd .agents/skills/onprem/virtualbox-operations
hostname
VBoxManage list vms
VBoxManage list runningvms
./scripts/001-start.sh
```

1. Confirm the hostname displayed by the launcher. Choose the VM by number and check its UUID.
2. Enter `1` at the action prompt. Reproduce the delay during the 15-second sample. The launcher prints the report path and exits.
3. Run `./scripts/001-start.sh` again, select the same VM and enter `2`. Choose its bridged adapter. Supply the guest IPv4 address, short hostname, loopback IPv4 address and SSH username when prompted. This check requires a Linux guest with SSH on port 22, Python 3 and iproute2.
4. Compare the two greeting times. If both are slow, investigate guest CPU and scheduling. If only the bridge path is slow, check routing, drops and the virtual adapter. Repeat under similar load before changing settings.

If you need the guest details, run these commands in the guest console.

```bash
hostname -s
ip -br -4 addr
ip -4 route
```

Use the address on the guest's `lo` interface for the loopback prompt. Verify the SSH fingerprint before accepting a new host key. Enter passwords only at SSH or sudo prompts.

## Choose a workflow

| Action | When to use it |
| --- | --- |
| `1` | Inspect host hardware, physical NIC counters and timer warnings. |
| `2` | Compare SSH greeting and process-start times on the host and guest. |
| `3` | Run the [VM health dashboard](#vm-health-dashboard) for all metrics or a single category. |
| `g` | Open [guided checks and service tools](references/workflows.md). Choose workflow 1 for prompted diagnostics or 12 for combined checks. Some other choices change guest settings. |
| `c` | Test a lower vCPU count with the VM powered off. |
| `n` | Test VirtIO on one bridged adapter with the VM powered off. Verify guest driver support first. |
| `r` | Restore the pending CPU or NIC change with the VM powered off. |
| `s` | Request a normal ACPI shutdown and wait for powered-off state. |
| `h` | Start the selected root-owned VM headless in the background. |
| `b` | Offer to install or re-enable the Debian boot service. |
| `d` | Disable future boot starts without stopping the current guest. |
| `a` | Keep a successful trial and retire automatic rollback. |

If VirtualBox reports a powered-off VM while its process is running, stop and check the VM owner and session. Do not start a second instance. To read saved settings and logs without a working VirtualBox session, supply the configuration file interactively.

```bash
read -r -p 'Absolute path to the .vbox file: ' VM_CONFIG
./scripts/001-start.sh --inventory "$VM_CONFIG"
```

## Headless start, graceful shutdown and Debian boot

For the original `001-start.sh` lifecycle actions, use a root login on the physical host **only for VMs already registered to that account**. Use `002-auto.sh` above for an alternate owner. These actions use the standard root VirtualBox registry. If the VM belongs to another account, return to that account and avoid registering a duplicate. Keep a tested backup and an independent guest console available.

1. Run `./scripts/001-start.sh`, confirm the physical hostname and select the guest by UUID. If it is already off, skip shutdown.
2. To shut down, choose `s` and type `SHUTDOWN`. The [lifecycle helper](scripts/lifecycle.py) sends one ACPI power button event and checks for poweroff for up to about three minutes. A guest may ignore the button or display a prompt. On timeout inspect the console. Do not proceed with offline edits until the VM is off.
3. Run the launcher again. Choose `h` and type `START`. The VM runs headless with its current settings. Test SSH and the application in a second terminal. The launcher checks VM state only.
4. When asked whether all fixes passed and the VM should start at boot, press Enter to skip. To opt in, answer `y`, review the paths and type `ENABLE`. This prompt also follows acceptance of a pending trial with `a`. Use `b` later if you need more time. Resolve any pending CPU or NIC trial first.

The installer creates a root-owned helper in `/usr/local/libexec` and a per-UUID unit in `/etc/systemd/system`. The unit runs as UID 0. It waits for the VM configuration mount and network-online target. Verify any separately mounted virtual disks and avoid competing autostart jobs. The installer runs `systemd-analyze verify` before enabling. It does not reboot the host or immediately start the unit. A VM already running manually stays under manual control until the next managed start.

The managed unit requests ACPI shutdown on service stop. A host shutdown can still interrupt a guest that ignores ACPI. Do a supervised stop test during an approved window. The service does not unload KVM drivers or restart crashed guests. Check driver conflicts before relying on automatic startup.

### Check or disable startup

Use the exact unit name printed by the launcher. A newly enabled service can be inactive before its first start. A oneshot service may still say active after a guest shuts itself down. Always check the VM directly.

```bash
read -r -p 'Managed unit name: ' unit
systemctl is-enabled "$unit"
systemctl show "$unit" -p ActiveState -p Result -p ExecMainStatus
VBoxManage list runningvms
```

Use `d` and type `DISABLE` to prevent future boot starts. This leaves the installed files and any active guest in place. For downtime, request shutdown separately via `s`. To re-enable, choose `b`.

## Back up a VM to another disk

Before changing the host boot configuration, use [006-vm-backup.sh](scripts/006-vm-backup.sh) in a root login shell on the physical Debian host. Use a trusted checkout. This is an **offline** backup. Schedule downtime for a graceful shutdown, copy, full comparison and checksum. Use a stable terminal session. Keep the guest online during planning.

### Run the guided inspection and backup

From the skill directory on the physical host, start one interactive session.

```bash
./scripts/006-vm-backup.sh guide
```

On Debian with GNU Readline, use Backspace, Delete and arrow keys to edit the current line. Control-U clears back to the start of the line. Invalid numbers and mistyped confirmation phrases prompt again. Pressing Enter on an empty restart prompt leaves the guest off.

1. Type `TEST` to run the local suite and show its summary, or press Enter to skip it. Confirm the physical hostname, enter the registered Linux owner and select the VM by number. Check the live VM settings, service state if managed, storage requirement and disk inventory.
2. Select an existing ext4 partition by number. Check the displayed device and filesystem UUID. The guide excludes the system, boot and VM disks. It accepts unmounted partitions or a single mount at `/mnt/vm-backups`. It requires e2fsprogs and GNU coreutils in addition to the tools below.
3. For an unmounted partition, type the displayed `INSPECT <device>` phrase to create the empty mount point if needed and mount by UUID with `ro,noload,nodev,nosuid,noexec`. An existing inspection mount skips this prompt. The guide checks device identity, filesystem root and flags, including the `norecovery` spelling of `noload`. It reports filesystem usage, hidden entries, top-level directory sizes and the source VM directory size. Keep filenames private.
4. At the read-only prompt type `DETACH` to unmount and finish, or press Enter to continue. **Press Enter again at WRITE to finish inspection with the disk still read-only.** For an approved writable session type the displayed `WRITE <device>` phrase. The guide unmounts normally, rechecks the partition and clean filesystem state, then mounts it writable with nodev, nosuid and noexec. A busy mount stops the operation. A failed transition may leave the partition unmounted. Rerun the guide to inspect the current state. The guide never formats a partition or edits fstab.
5. On a verified writable mount, review capacity and ownership. Press Enter to leave the VM alone or type `BACKUP` to plan downtime. Only the next exact confirmation authorizes the backup and, for a running VM, shutdown. Follow the restart instructions below. Type `VERIFY` when offered to recheck the new archive.
6. At the final prompt type `DETACH` to release the writable disk when no process is using it. Enter keeps it mounted. Never force a busy unmount. The guide can mount it read-only again later.

The guide accepts a disk root owned by the selected VM owner only when its mode is exactly `0700`. The backup process creates a private administrator-owned `VirtualBox-Backups` folder and holds it open during the copy. It does not change existing ownership. The filesystem owner can still rename that folder. Keep a separate protected copy for recovery.

### Check disks without mounting

From this skill directory run the two read-only commands separately.

```bash
./scripts/006-vm-backup.sh disks
./scripts/006-vm-backup.sh preview
```

The first lists local block filesystems, mount points, capacity and available space. The second asks for the physical hostname, Linux VM owner and registered VM. It checks live VirtualBox inventory, directory contents and package activity. Select only a numbered eligible destination during creation. Numbers can change between runs. Confirm the mount and device again. If a disk looks unmounted, compare with `lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS` in the host terminal. The standalone `disks` and `preview` commands leave mounts unchanged.

- Requires Python 3.9+, util-linux, GNU tar, runuser, fuser and VirtualBox. For standalone creation use a writable ext4 or XFS mount on a separate local disk with the ownership limits above. Standard partitions and whole disks are supported. Check underlying physical separation yourself on hardware RAID or virtual storage. Stacked storage such as LVM and encrypted mappings cannot be selected. The system and VM disks are excluded, including other partitions on them.
- Use one dedicated VM directory containing its settings, ordinary local VDI attachments and local firmware state. Stop on snapshots, shared or external disks, links or unexpected ownership. Check any absolute media paths before restoring elsewhere. External optical images, shared host folders, encryption keys held elsewhere and host services need their own recovery plan.
- Space planning uses logical file sizes plus overhead and the larger of 1 GiB or 5 percent. Sparse disks can make this conservative. No old backups are pruned. Keep another independent copy for host loss. The archive is private and unencrypted.

### Create and verify a backup

```bash
./scripts/006-vm-backup.sh create
```

1. Repeat host and VM selection. Choose a destination number after reviewing its free space. Confirm the maintenance window and recovery access. Type the exact phrase displayed for the selected UUID. Before confirmation the script never stops the guest.
2. For a running VM the launcher requests graceful shutdown using the managed service or owner-aware ACPI path. It checks power-off and disk release. Never launch the guest or edit files while copying. A failed shutdown or interrupted copy may leave it off. There is no forced shutdown.
3. GNU tar runs as the selected owner. The script compares the archive with the stopped source and records SHA-256. It renames the staging folder only after the checks pass. The layout is `<mount>/VirtualBox-Backups/<VM-UUID>/<UTC-timestamp>/` with `vm.tar` and `SHA256SUMS`. Folders ending in `.partial` are incomplete. Retain prior copies until a newer restore passes.
4. For a previously running guest type `START` at the separate restart prompt if approved. Enter leaves it off. Check the owner’s running list, SSH and application access. If the process stopped early, inspect the VM and service first, then use [002-auto.sh](scripts/002-auto.sh) action `t` only after confirming a start and reviewing any proposed CPU change.
5. Use the printed timestamp directory to recheck the archive before recovery.

```bash
read -r -p 'Completed backup directory: ' backup
./scripts/006-vm-backup.sh verify "$backup"
```

See [the restore rehearsal](references/workflows.md#restore-a-cold-backup-in-isolation). Checksums detect changes to the archive. A successful isolated restore and working console access must be confirmed separately. Archive tests use real GNU tar on temporary files. A Debian host run completed graceful shutdown, archive comparison, guest restart, checksum verification and disk detach. Verify restoration independently for each deployment.

## Check guest availability during a session conflict

Use the updated skill on your usual workstation. The host and workstation can have different routes, DNS and SSH credentials. Start `sh start.sh` and choose **3 Trusted client / workstation → 4 Guest availability**. Windows users can run `.\start.bat` from PowerShell.

1. Press Enter for existing SSH keys or type `LOGIN` for OpenSSH prompts. Type `CHECK` to approve the probes. Enter credentials only into OpenSSH itself.
2. Enter the guest SSH alias or `user@host` with a verified host key. The script checks an authenticated response.
3. Enter the Webmin HTTPS URL. The default port is 10000. Supply an expected public page marker or press Enter for HTTP status only. TLS trust checks stay enabled.
4. Enter each application's read-only health URL and optional expected text. Press Enter at the next URL prompt to finish. Keep credentials and query strings out of URLs.

The summary distinguishes passed, failed and skipped probes. A Webmin page check does not test an authenticated Webmin session. Neither successful nor failed client probes establish VM ownership or disk release. Do not start a second copy.

## Check application health after a restart

Choose trusted client, then application checks from the launcher on a trusted client on the same network path as the user. A host-side run measures only the host's access. Use a normal unprivileged account with Python 3.9+, Bash and the relevant existing client profiles. No root login is required. Run from the skill directory.

The main menu handles dependency checks. The standalone [Unix health helper](scripts/008-application-health.sh) remains available for older workflows.

Type `CHECK` to begin. Enter one approved target at a time. Press Enter on an empty target to finish a list or skip that category. Keep passwords, tokens, query strings and private data out of the prompts. Targets are used for this run only. The checker prints the category, outcome and elapsed time.

| Prompt | Input | Evidence |
| --- | --- | --- |
| SSH | Trusted SSH alias or `user@host` with a verified host key, existing noninteractive credentials and no configured remote command | OpenSSH authenticates and checks a fixed echo response. Batch mode prevents password prompts unless you select `LOGIN` in the role launcher. |
| Webmin | Full HTTPS URL, usually ending in port 10000, with the expected login page text | TLS identity, HTTP 2xx and optional marker. Use a trusted certificate. |
| Website | One or more final HTTP or HTTPS URLs with public text expected on the page | HTTP 2xx and any supplied marker in the first MiB. Redirects fail. |
| Database | Enter `pg` and a PostgreSQL service name or `mysql` and a MySQL login path. Repeat for each database. | Existing least-privilege client profiles must point to the intended server. The client must return 1 for `SELECT 1`. This tests connectivity and query execution. |
| Application | One or more safe GET health endpoints and expected success text | Use a readiness endpoint that exercises dependencies. Verify authenticated workflows and business data separately. |

Exit code 0 means all five categories ran and passed the selected checks. Code 1 indicates a failed probe. Code 2 indicates incomplete coverage or cancellation at the initial prompt. Missing clients and certificate failures need investigation. Never bypass certificate or SSH identity checks just to get a passing result. No service restart, credential enrollment or configuration change is performed.

## Rehearse a restore without starting a VM

Run [007-vm-restore.sh](scripts/007-vm-restore.sh) from the skill directory in a trusted Debian root login shell. It uses the existing backup disk discovery helpers and expects an ext4 partition from the guided backup workflow. Use only trusted backups. A checksum stored beside an archive detects corruption but cannot authenticate the source.

```bash
./scripts/007-vm-restore.sh
```

| Option | Action |
| --- | --- |
| 1 | Review block devices. Confirm the backup device and UUID from your own records. |
| 2 | Select the backup partition. For an unmounted disk type the displayed `INSPECT` phrase. Only a verified read-only mount at `/mnt/vm-backups` is accepted. A writable mount must be safely detached first. |
| 3 | List completed backups by VM UUID, UTC timestamp and archive size. Staging directories are excluded. |
| 4 | Select the exact recovery point by number. A new selection clears prior verification. |
| 5 | Check SHA-256 against the recorded manifest. Compare with a separately retained digest if available. |
| 6 | Preview member count, logical space requirement and free space on the destination. No extraction yet. |
| 7 | After confirming capacity and I/O impact, type `RESTORE` followed by the displayed timestamp. The script rechecks the checksum and creates a unique private directory under `/var/backups/VirtualBox-Rehearsals/`. |
| 8 | Check VM identity, local disk attachments and normal VDI 1.1 headers against the saved settings. Unsupported layouts stop here. |
| 9 | Type `PLAN` to create an adjacent private checklist with the VM settings summary, disk names and transfer hashes. Follow it on a separate test host. |
| 10 | Type `DETACH` to unmount the verified read-only disk. |
| 0 | Exit. Mounts and rehearsal files persist until explicitly released. |

Extraction uses exclusive file creation and reads regular files and directories only. Absolute archive paths, traversal, duplicates, links and devices are rejected. Sparse files can expand to their logical size. The preview reserves at least 1 GiB or 10 percent additional working space and leaves at least 2 GiB or 10 percent of the destination filesystem free. Avoid concurrent heavy writes. Every extracted file is re-read and compared against the member stream. Leave any failed `.partial` tree out of recovery.

The rehearsal does not register the original settings, start a guest, connect a network or replace a production file. A successful option 8 is an offline check. Follow [the separate-host procedure](references/workflows.md#restore-a-cold-backup-in-isolation) before declaring a tested restore. For cleanup, review the printed private path and remove only that rehearsal copy and its adjacent plan with explicit approval. Retain the original archive and independent recovery records.

## Before rebooting a Debian host

Use [the pre-reboot launcher](scripts/003-pre-reboot.sh) from an administrator shell in this skill directory. It expects a persistent startup service installed by this skill, a file-backed guest, and the host utilities runuser and fuser. Use a direct connection to the physical host with recovery access.

```bash
./scripts/003-pre-reboot.sh
```

1. Confirm the physical hostname, enter the VM owner's Linux login and select the guest UUID. The script checks the registered configuration and boot service before requesting downtime.
2. After confirming backups, console access and a maintenance window, enter `SHUTDOWN`. An active managed unit uses its stop action. For a manually started VM the launcher requests ACPI shutdown under the selected owner. It never forces power off or reboots the host.
3. Wait for `PRE-REBOOT PASS`. The script checks the powered-off state, disk release, inactive but enabled service and remaining VirtualBox guest processes. An already-off guest skips the shutdown request. On failure, inspect the guest console and unit status. If the VM stopped but the maintenance is cancelled, use the owner-aware launcher to start it again after verifying the state.
4. Check other host workloads separately. When ready, the operator can reboot the physical machine. Reconnect after boot, run the [post-boot audit](#after-rebooting-a-debian-host) and verify actual guest connectivity before declaring success. Never launch a duplicate instance if service and VM states disagree.

## After rebooting a Debian host

Run the [read-only audit](scripts/004-post-boot.sh) in a root login shell on the physical Debian host, from this skill directory. Use a trusted copy of the scripts. The examples target Linux with systemd, procfs and sysfs. The full workflow has simulated test coverage only.

```bash
./scripts/004-post-boot.sh
```

1. Confirm the hostname, enter the Linux account that owns the VM and select its UUID. If registration or storage is unavailable, check the mount and owner first.
2. Compare the installed service’s numeric user, enablement, active state and result with the owner's VirtualBox state and running list. The audit scans this boot’s unit journal for Intel and AMD virtualization conflicts. A conflict earlier in the same boot still warrants review after a successful retry.
3. If the guest is running, check startup time, SSH and application access from a normal client. A manual start can mask an earlier boot failure. If the states disagree, stop and resolve the discrepancy before retrying.

To check KVM independently, even when the VM registry is unavailable, run the following command.

```bash
./scripts/004-post-boot.sh --kvm-only
```

The scan shows module reference counts, `enable_virt_at_load`, PIDs with visible KVM descriptors and possible hypervisor or management processes. It omits process arguments and raw journal messages. A zero reference count can coexist with `enable_virt_at_load=Y`. Review idle VM definitions, container device mappings and scheduled jobs separately. A process name alone cannot establish KVM use.

Exit status `0` means the requested checks found no issue in this snapshot. Status `2` means review is needed, including when the host lacks a visible `/dev/kvm` device. Status `1` indicates cancellation or a launcher error. Neither mode writes an automation report, changes modules, restarts services or reboots the host. No rollback is needed. Obtain separate approval for any recovery action.

## Guarded shutdown, restart and CPU change

In the skill directory on the physical Debian host, run `sh start.sh` in a normal root login. Choose **1 Physical host → 18 Debian guarded stop, restart, CPU change or emergency stop**. Confirm the host, enter the Linux account that owns the settings and select the VM by UUID and path. Review the session audit and specification preview. **0** exits.

| Choice | Operation | Result |
| --- | --- | --- |
| 1 | 🛑 Graceful stop | Verify poweroff and disk release. Leave the VM off. |
| 2 | 🔄 Graceful restart | Stop, verify, recheck host readiness and boot under the settings owner. |
| 3 | 🔧 Graceful stop, CPU change and start | Ask for the new total and backup choice, shut down, apply the approved offline change, then boot and verify. |
| 4 | 🟢 Start | Only for a confirmed powered-off VM with released disks. |
| 5 | 🚨 Emergency VirtualBox hard power-off | Only available to a verified running owner session. |
| 6 | ⚠️ Emergency SIGTERM | Send one termination request to the verified headless process. Guest shutdown is not guaranteed. |
| 7 | ❌ Last resort SIGKILL | Abruptly stop only the verified process. No guest cleanup is possible. |
| 0 | 🔙 Cancel | Return to the menu without a power action. |

### When VirtualBox reports poweroff but a process holds the disk

Run **1 → 17** first. If both accounts report poweroff and one target process remains, **1 → 18** can inspect it for guarded recovery. The normal resource menu still blocks changes in this state. If root actually lists the VM as running, follow the [owner handoff](#return-a-running-guest-to-the-settings-owner) instead.

The host needs Linux PID descriptors, Python 3.9+, access to procfs, the packaged `/usr/lib/virtualbox/VBoxHeadless` executable and ordinary local VDI files in a dedicated directory without snapshots. The helper checks the executable, exact `--startvm` UUID, process owner and start time, and matches the open disk files by device and inode. The process must belong to root or the selected owner. An ambiguous match blocks the operation. No PID is entered by hand.

At the guest SSH prompt, use a trusted alias or include the guest username with an IPv4 address. Ctrl+U clears the line in terminals with GNU readline. Enter accepts a displayed default. Type `-` to cancel. The initial identity check cannot request shutdown. Verify the guest UUID before approving downtime.

A tracked session uses VirtualBox ACPI. For a detached process, use a trusted SSH destination from the host administrator account. Keep strict host key checking enabled. The guest needs Linux, systemd, DMI identity, Python 3, sudo, free and df.

- **1 Terminal** lets SSH and sudo prompt directly on the physical server. Expect separate logins for inspection, approved shutdown and post-boot verification. Wait for guest SSH to come up before pressing Enter after restart.
- **2 Noninteractive key** uses existing key access and noninteractive sudo. Do not grant unrestricted passwordless Python for this workflow.

The [guest helper](scripts/guest_power.py) checks virtualization, rejects the physical hostname and compares the hardware UUID in both SMBIOS byte orders before each action. The preview shows hostname, login user, CPU count, DMI UUID, memory, swap and root filesystem usage. A failed probe stops before shutdown.

If SSH disconnects without confirming shutdown, the wizard waits for the selected process to exit and checks both inventories and disk release. It stops before editing or restarting. After an external shutdown or interrupted run, use **1 → 17** and look for **Verified poweroff and disk release**. Review any service failures. For an offline guest use **16 → 1** to change CPUs and **18 → 4** to start under the settings owner after checking the saved count.

### Example trial from two to four CPUs

1. Verify a tested recovery copy, console access and downtime. Quiesce application writes. Choose **1 → 18 → select the VM → 3**. Enter the SSH endpoint if requested. Verify the current count is two. Enter **4** as the new total and answer the backup question.
2. Review the target and type the displayed `STOP FOR CPU <UUID>` only when ready. The helper saves settings, requests graceful shutdown once and waits for process exit. It requires both inventories to agree and verifies disk release. A timeout never escalates.
3. Review the offline preview and preflight. The displayed `APPLY <UUID>` authorizes the change and owner restart. If you requested a full backup, complete the separate disk and archive approvals. The backup must verify before the edit. Cancellation or failure after shutdown can leave the VM off.
4. The workflow checks the offline CPU count, starts under the settings owner, and verifies the running allocation. On the SSH recovery path it also checks the guest UUID and visible CPUs after boot. Confirm application access from the usual workstation using **3 → 4**. To revert a verified change, use **1 → 16 → 9** and review the previous count before approval. If a cleanly stopped VM needs only a start, use **1 → 18 → 4** after a fresh audit.

### Emergency stop limits

Use a separate emergency action only for an unresponsive guest after graceful recovery has failed. These actions can permanently lose data, corrupt filesystems and databases or leave VirtualBox in an aborted state. They require two separate typed confirmations including the method, VM UUID and current PID. Signal operations use a Linux PID descriptor so a recycled PID cannot redirect the signal. No targeting by process name, session manager termination or automatic escalation is supported.

After an emergency stop, the helper checks exit and attempts to verify poweroff and disk release. It never starts or edits the VM automatically. Recheck **1 → 17**, the service journal, disk state and recovery plan. Treat any aborted or unresolved state as a recovery incident. A settings copy cannot restore lost data. Use an isolated restore from a tested archive when necessary. The power workflow has simulated test coverage. Validate it on a disposable guest before production use.

## Diagnose a VM session ownership conflict

If inspection says running but the selected account reports poweroff, leave the VM alone while checking the two views. From a normal root login on the physical Debian host, run `sh start.sh` from the skill directory. Choose **1 Physical host / VirtualBox owner → 17 Debian VM session diagnosis and owner recovery**. Confirm the host, enter the Linux login that owns the VM settings and select the UUID. Custom VirtualBox session paths are unsupported.

The [session checker](scripts/vm_sessions.py) looks up the selected UUID in both root's and the owner's registered and running lists. It compares their live VM state and configuration paths with the XML and file UID. It reports VM processes and session managers by UID, PID and parent PID without dumping command lines. It checks the per-VM systemd unit, including the configured user, active state, result and control group when available. A VBoxSVC process alone does not establish which guest is running.

The script discovers current PIDs on each run and reports Linux usernames, process states and elapsed times. For matching guests it lists open VDI, settings and VBox.log paths. Keep those paths private. An empty list does not establish disk release. The dedicated audit summarizes recognized events in the last 25 current-boot service journal entries, including power-state timeouts. Raw messages stay out of the report. The resource wizard also shows the summary when inventories disagree or the unit has failed.

If both accounts report poweroff while a matching process exists, treat the guest as potentially live. Run [the guest availability menu](#check-guest-availability-during-a-session-conflict) on the usual workstation. The session audit still blocks unsafe starts and handoffs. See [guarded shutdown and restart](#guarded-shutdown-restart-and-cpu-change) for the dedicated recovery menu.

| Result | Next action |
| --- | --- |
| Owner session verified | Check power state. Use **16** for the resource preview. A shared registration alone needs no restart. |
| Root-owned private settings after shutdown | Choose **17** with the intended non-root owner for [offline repair](#repair-a-root-owned-settings-file-after-shutdown). |
| Other settings owner mismatch | Reopen **17** with the login for the reported settings UID. |
| Both accounts claim the VM, paths differ, a process is missing, service state conflicts or access is incomplete | Stop and resolve the reported discrepancy from the host console. Never use a second start to test the result. |
| Root alone runs the matching VM and the selected non-root owner reports poweroff | Review the proposed handoff. Press Enter to cancel without a shutdown. |

### Repair a root-owned settings file after shutdown

From a root login on the physical host, run `sh start.sh` and choose **1 → 17**. Enter the intended non-root Linux login and select the VM by UUID and settings path. The [ownership helper](scripts/settings_owner.py) shows account groups, directory entries, numeric ownership, permissions, byte sizes and whether that login can read the configuration. It does not print file contents.

If root owns an unreadable, single-link, mode `0600` settings file, the helper checks both registrations, the XML UUID, root's powered-off state, the owner's running list, VM processes, service state and open files. It requires the intended owner to own the private VM directory and attached local VDI files. Snapshots, ambiguous paths, active sessions and busy files block repair.

1. Check the proposed file, UID and primary GID. Press Enter to cancel or type the displayed `REPAIR <UUID>` exactly.
2. The helper repeats the checks and verifies the same open file before assigning its owner, group and mode `0600`. It leaves disks, previous settings, logs, service definitions and registration records alone.
3. Look for **Configuration readable by selected owner**, **Verified poweroff and disk release** and **Ownership repair verified**. If a later check fails, the ownership change may already have succeeded. Repeat **17** to inspect the current state. Review any failed startup service separately.
4. The guest stays off. Use **16 → 1** for a CPU change, choose a backup and review the approval. Verify the saved count before starting through **18 → 4**.

### Return a running guest to the settings owner

The separate `HANDOFF <UUID>` confirmation authorizes downtime for one graceful shutdown and restart. Check a tested backup, recovery console and maintenance window first. The handoff saves a settings copy. It cannot create a full backup of a running guest. The optional resource backup prompt belongs to the later change.

Before stopping, the helper rechecks the PID, registrations, service, disk access, ACPI and KVM risk. It sends ACPI through the verified root session. Both accounts must then report poweroff, the matching process must be gone, and the disks must be released. Only then can the selected owner start the VM through its managed unit or the headless helper. The script checks the running process and inventories again and exits. It never unregisters a VM, rewrites ownership, kills a process or starts a second copy.

If shutdown or restart cannot be verified, the guest may remain off. Reopen **17** before retrying. Review the console and service journal if the check fails. Restore service under the verified owner only after poweroff and disk release are confirmed. No CPU or disk setting is changed by the handoff. Verify SSH and applications from the usual client before planning a separate resource change. A registration remains visible to both accounts. The Debian portable start and stop options reject a different settings owner.

The resource wizard runs the same audit automatically and repeats it before applying a change. The recovery path has simulated test coverage. A live handoff needs separate verification on a disposable VM.

## Change VM resources

Run `sh start.sh` as the Debian host administrator and choose **Physical host** → **Debian change CPUs, RAM, network adapters or guest storage**. Select the registered owner and VM, review the current values, choose an operation and approve the displayed UUID. Each run handles one change. Confirm a tested backup, a maintenance window and recovery console first.

In **11 Owner diagnostics**, `a` accepts a tested CPU or NIC trial and `r` rolls it back. They appear only when the current account has a pending trial for the selected VM. Option 16 has its own undo history. Never create a trial record by hand.

### Increase a VM from two to four vCPUs

1. Run `sh start.sh` in the skill directory as the Debian host administrator. Choose **1 Physical host / VirtualBox owner**. The launcher displays read-only diagnostics for the current account. The selected owner's registration is checked separately.
2. Choose **16 Debian change CPUs, RAM, network adapters or guest storage**. Use the label if numbering changes. The launcher checks required host tools. Use **T** for missing software if prompted. If you chose **2 Inspect one registered VM**, enter the VM number alone (for example, `1`), then type `CHANGE` to continue with its UUID. Enter returns to the host menu.
3. Confirm the hostname, enter the Linux account that owns the VM and select the correct UUID and settings path. If the [session audit](#diagnose-a-vm-session-ownership-conflict) detects a conflict, resolve it first. Read **Current VM specifications** before choosing an operation. Verify the name, UUID, state, configured guest OS, vCPUs, memory, hard disks and network adapters. Disk capacity is the virtual size. Size on host measures image storage. Neither measures guest filesystem free space. Unavailable sizes appear as `unknown`. A conflicting disk identity stops the wizard. Choose **0** to return without changing the VM.
4. If the preview shows two vCPUs, choose **1 vCPUs** at **Which resource do you want to change?** and enter **4** as the new total. Before approval the wizard checks the available CPU range, I/O APIC, CPU hot-plug, managed service state and disk access. For a running guest it checks ACPI and looks for KVM conflicts. Resolve any reported failure before retrying.
5. Review `Proposed vCPU change: 2 -> 4`, **Resource preflight PASS**, console access and downtime. Answer the [backup question](#backup-choice-before-a-resource-change). Enter the displayed `APPLY <UUID>` only when ready. The wizard rechecks before shutdown, verifies released disks and saves the configuration before editing. A running VM is restarted and its VirtualBox settings are checked again.
6. Verify application health. To reverse the latest change, return through `sh start.sh` and the same resource menu, choose **9 Undo** and verify the proposed previous values before approval.

### Backup choice before a resource change

After selecting a change, answer **Create a full VM backup before this change?**

- **Yes** starts the guided offline backup after you confirm the change. Select a separate eligible ext4 partition and follow the mount and backup confirmations. The wizard compares the VM folder archive with the offline source and checks SHA-256 before proceeding. The archive excludes external files and host services. A checksum cannot establish that the guest will boot.
- **No** skips a new full archive. Choose this only with an existing tested backup. Offline configuration changes still save the settings XML, which excludes virtual disk data.
- **Enter** cancels before shutdown. A cancelled or failed backup stops the resource change. A failure after shutdown can leave the guest off. Verify power state before retrying.

A running VM stays offline for copying, comparison, hashing and the CPU, RAM, network or disk addition change. The wizard then restarts it. Mount repair with backup requires a restart. Disk removal with backup requires a second shutdown after the guest unmounts the volume.

### Available resource operations

| Selection | Automated actions |
| --- | --- |
| vCPUs or RAM | Set a higher or lower count or MiB value. Check the guest OS minimum before reducing either. |
| Network adapter model | Select an enabled NAT or bridged slot and a supported emulated model or VirtIO. Confirm guest driver support first. |
| Network attachment | Switch to NAT or select a listed host bridge. A changed route or address can interrupt SSH and public services. |
| Add data disk | Enter a name and GiB size. Prepare a new ext4 image and dynamic VDI, expand SATA if needed, attach, restart and persist the UUID mount at `/mnt/<name>`. |
| Unmount and detach | Verify the managed disk, unmount normally, remove only its managed fstab entry and detach. The VDI remains beside the VM with a `.vdi.offline` suffix. This does not reclaim host space. |
| Reattach and mount | Verify the retained VDI identity and restore the attachment and mount without formatting. |
| Repair persistent mount | Retry the mount and fstab entry for an attached disk without restarting. |
| Undo last change | Restore the previous CPU, RAM or network values if the corresponding settings still match. |

The host needs VirtualBox 7.2, Python 3.9+, systemd, runuser and fuser. The wizard requests a graceful shutdown for a running VM, verifies offline changes, then restores its running state. A powered-off VM stays off for CPU, RAM and network operations. Failure can leave the VM off. Inspect the reported state before retrying. Confirm guest connectivity and application health after restart.

Storage requires a running Linux guest with a stable SSH endpoint, a trusted key in the administrator’s SSH configuration, existing noninteractive sudo access for guest Python 3, readable DMI UUID, util-linux and ext4 support. The host needs OpenSSH and e2fsprogs. Use a dedicated VM directory, a single AHCI controller with the system disk at port zero and no snapshots. Stop application writes before removal. A busy mount blocks detachment. The wizard never formats a guest block device. New mounts belong to root.

Keep the private per-VM records under `/root/.vbox-resources` with your recovery materials. They include disk identities, prior settings and configuration copies. Back these records up separately from the VM directory. If SSH fails after attachment, restore connectivity and choose **Repair persistent mount**. If removal stops after guest unmount, use the same repair action while attached or **Reattach and mount** after detachment.

Tests simulate VirtualBox lifecycle and SSH. Image creation was exercised with a disposable ext4 image and VirtualBox 7.2. Validate a complete cycle on a disposable VM before production use.

## Troubleshoot ACPI shutdown

If the journal shows `VBOX_E_INVALID_OBJECT_STATE` during a status poll after ACPI, the guest may be releasing its console. The helper retries the read within the existing 180-second deadline. It sends ACPI once. If verification times out, check the console and the owner’s VM state before taking further action.

Existing services use a separate copy of `scripts/lifecycle.py`. Re-enabling the unit leaves that copy unchanged. During approved maintenance, compare the installed helper named in `ExecStop` with the reviewed source, back up the original with its ownership and mode, and deploy the reviewed copy atomically. Verify a supervised stop and start and check the journal. Restore the original helper if verification fails.

## Configure KVM on demand

Use [005-kvm-fix.sh](scripts/005-kvm-fix.sh) after confirming a hardware virtualization conflict and checking for competing workloads. Debian with initramfs-tools, kmod, Python 3.9+ and a modular KVM driver supporting [enable_virt_at_load](https://docs.kernel.org/admin-guide/kernel-parameters.html) is required. Keep firmware virtualization enabled. KVM can still compete with VirtualBox when a KVM guest starts.

1. Run `./scripts/005-kvm-fix.sh preview` in the physical host root shell. The default preview reads module options and lists the running kernel's initramfs. Verify that this kernel is the intended next boot target.
2. With maintenance approval, console access, a tested backup and no package operations underway, run `./scripts/005-kvm-fix.sh apply`. Confirm a tested VM restore and a working recovery console with `READY`, then confirm the exact host. The helper checks Debian package locks and looks for running kernel maintenance processes. Avoid starting updates during the operation. This creates `/etc/modprobe.d/virtualbox-kvm.conf` with `options kvm enable_virt_at_load=0` and rebuilds the running kernel's initramfs. The option affects all host users on subsequent module loads. Other existing kernel images are unchanged. The script leaves loaded modules, VMs and services alone.
3. Run `./scripts/005-kvm-fix.sh verify`. Check the effective option and presence of the file in the image. This cannot prove the next boot will succeed. If a rebuild fails, do not reboot. Inspect the configuration and image against the private backup printed under `/var/backups`. The helper attempts to undo its configuration edit on failure. Boot image recovery is manual.
4. After a separately approved [graceful shutdown](#before-rebooting-a-debian-host) and host restart, run `./scripts/005-kvm-fix.sh post-boot` and `./scripts/004-post-boot.sh`. Confirm a new boot, check the journal for unattended startup and test applications. A missing live parameter leaves verification incomplete. Avoid loading KVM just to test it.
5. For approved rollback, run `./scripts/005-kvm-fix.sh rollback`. This removes only the unchanged managed configuration and refreshes the running kernel image. Review other images separately if kernels changed. The original conflict may recur on subsequent boots.

Apply and rollback tests simulate the boot tools. Verify in a disposable Debian VM before using these operations in production.

## Verify and undo changes

Before changing a production VM, confirm approval, a working backup, a maintenance window and console access. The XML backup excludes disk data. The CPU and NIC actions leave shutdown and startup to the operator.

Test one change at a time. Boot normally, verify the guest address and route, then repeat actions 1 and 2 and test the original application from its usual client. If performance or connectivity worsens, shut down cleanly and use `r` for the same UUID. Choose `a` only when satisfied. NAT and Webmin have [separate recovery steps](references/workflows.md#recovery-details).

Keep the private reports and rollback records under `${XDG_STATE_HOME:-$HOME/.local/state}/vbox-repair/` until the trial is complete. Do not publish raw logs or backups.

## Use with Codex or another project

Copy the entire `virtualbox-operations` folder, including its templates, into the destination project's `.agents/skills/` directory. From the repository root, this example creates a fresh installation and stops if the destination already exists.

```bash
read -r -p 'Existing destination project directory: ' project
test -d "$project" &&
  mkdir -p "$project/.agents/skills" &&
  mkdir "$project/.agents/skills/virtualbox-operations" &&
  cp -R .agents/skills/onprem/virtualbox-operations/. "$project/.agents/skills/virtualbox-operations/"
```

Open the destination project in Codex and try this prompt.

> Use $virtualbox-operations to diagnose slow SSH on my Debian VirtualBox host. Start with read-only checks and ask before changing anything.

See [SKILL.md](SKILL.md) for the agent instructions. Choose **Run portable self-tests** on any role or **Run complete Debian test suite** on a Debian host. The suite uses temporary files and simulated VM actions.

## Illustrated workflow

![VirtualBox recovery workflow workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

### Walk through the task

1. Choose host or guest role.
2. Inspect VM name and UUID.
3. Review stored job history.
4. Run targeted diagnostics.
5. Approve one reversible trial.
6. Check results and keep or revert.

Never repeat an interrupted creation blindly. Inspect the recorded UUID and any pending rollback first.

### Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For virtualbox-operations, what evidence should I gather before I proceed from "Review stored job history" to "Run targeted diagnostics"? How can I verify the result of "Check results and keep or revert"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **virtualbox-operations** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Review stored job history.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Check results and keep or revert.?, then choose **L** at the retrieval prompt. The graph in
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

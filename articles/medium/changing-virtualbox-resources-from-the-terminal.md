# How I plan a VirtualBox CPU change from the terminal

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

*I want to try four vCPUs on a Debian guest that runs well with two. Before I touch the CPU count, I want to know which VM will stop, what I can recover and how I’ll judge the result.*

I inspected the same VirtualBox guest twice. Each time I got a line like this, with the identifying details changed.

```text
VM 'birch-vm' <VM-UUID> running 2 CPUs 16384 MiB
```

Then I was back at the main menu. I’d found the right machine. Why did I have to find it again to change anything?

That extra selection worried me because two Linux accounts on this host had registered the same VM. During [an earlier performance investigation](why-i-cut-a-debian-vm-from-eight-vcpus-to-two.md), one account had shown a powered-off machine while the guest was still answering SSH. I wanted the next screen to remember the UUID and check it against the account that owned the settings file.

That’s how the `CHANGE` prompt made its way into [VirtualBox Operations](../../.agents/skills/onprem/virtualbox-operations/README.md). Here’s how I’d use it for the next CPU trial.

## What changes when Windows owns the VM?

The first decision is where to run the launcher. A Debian login prompt tells me what is running inside the VM. The computer that registered the guest determines which maintenance tools I can use.

On Windows, I would open PowerShell as the VM owner and run these commands from the repository root.

```powershell
Set-Location .\.agents\skills\onprem\virtualbox-operations
.\start.bat
```

With Python installed, the batch file opens the menu directly. That matters on a machine where PowerShell refuses to load `start.ps1`. I can leave the execution policy alone.

For the same two-to-four CPU trial, I would choose **1 Physical host**, then **2 Inspect** and record the UUID and original CPU count. With downtime approved, a tested backup and console access, I would use **5 Graceful ACPI shutdown** and wait for the VM to power off. A saved state is a reason to stop.

Then I would choose **9 Offline CPU, RAM or adapter 1 cable change**, select the same UUID and enter `4` for the total CPU count. The preview shows the old and new values. After approval the launcher reads the setting back and leaves the machine off. Starting it with **4 Start headless** is a separate decision. If the benchmark gets worse, I can repeat the approved offline change with `2`. That restores the CPU allocation. Recovering lost guest data would still require the backup.

The [host guide](../../.agents/skills/onprem/virtualbox-operations/references/hosts.md) covers macOS, RHEL, Fedora, CentOS and compatible FreeBSD installations too. On NetBSD I would use remote management unless I had verified a local port. With the Debian extensions, the portable editor is **19**. The rest of this walkthrough uses the Debian host wizard for owner checks, backups and resource trials.

I can find a paused trial in **H Job history** by searching for the VM name or UUID when recorded. At a prompt such as `STOP <vm-uuid>`, I can type `STOP`, press Tab and compare the completed UUID with my inventory. Enter is still the decision to proceed. A history entry alone cannot tell me whether the guest has stopped.

## Start with the machine you intend to stop

I use an administrator shell on the physical Debian host. From the repository root I run the launcher.

```bash
cd .agents/skills/onprem/virtualbox-operations
./start.sh
```

The resource wizard uses VirtualBox 7.2, Python 3.9 or newer, systemd, runuser and fuser. The launcher checks local tools. **T** opens the software setup menu. I also need an approved maintenance window, a tested recovery path and access to the host console if the guest loses networking.

I choose **1 Physical host / VirtualBox owner**, then **2 Inspect one registered VM**. If the prompt says `VM number (1-1, Enter cancels)`, I type just `1`. The two numbers describe the allowed range.

After the short inventory line, the launcher asks me to type `CHANGE` or press Enter to return. I type `CHANGE`, confirm the physical hostname and enter the Linux account that owns the VM. If that account doesn’t have the inspected UUID, the wizard stops.

There’s a second route for a host administrator whose own VirtualBox inventory is empty. From the physical host menu, choose **16 Debian change CPUs, RAM, network adapters or guest storage**. This route asks for the owner first and lists that account’s registered machines.

## Keeping the host and guest straight

One mistake was easy to make. I entered the guest login where the script expected a hostname. The launcher now shows the physical hostname and available addresses, suggests the VirtualBox owner and follows the VM UUID between menus. I can accept a bracketed suggestion with Enter or replace it. Guest Additions or a matching neighbor entry can supply the guest address. A login suggestion still needs a check because the VM owner and Debian account can differ.

From a workstation I’d choose **4 Remote physical host**, connect to the trusted SSH destination and check the server name and login. **1** shows its VirtualBox inventory. **2** opens the remote host menu. If the launcher is missing, **3** copies the runtime to a new private directory and suggests that directory on my next launch. The existing checkout stays untouched.

After the run, **5** fetches the HTML health report over SCP. The report stays private on my workstation. I still approve every transfer and VM change explicitly. Closing the launcher clears the temporary defaults on a normal exit.

## Check the guest and host from one workstation

After a CPU change I want to see what Debian is doing and how busy the physical server is. From `./start.sh` I choose **5** for the guest, enter its SSH alias and check the hostname and login. **1** streams a small Python sampler over SSH. I can repeat the check on the host with **4 → select server → 6 → 1**. Each run saves a separate HTML report on my workstation.

For repeated checks, **2** copies just the sampler into a private directory in the SSH user's home over SCP. I can approve the run separately or use **3** later. The launcher compares the copy's SHA-256 with my local version before running it. Both machines need Python 3 and verified SSH host keys.

The five-second sample shows CPU, memory, disk activity and network traffic. TCP timing measures the local SSH port, so a fast result can coexist with a slow connection from my laptop. On the physical server, VirtualBox counts reflect the SSH account's own inventory.

## When two accounts disagree

On my first live attempt with `CHANGE`, the script stopped before showing the resource menu. The settings file belonged to the account I’d entered. The current and previous XML both showed two CPUs. Then I saw this message.

```text
Active VM process despite offline state.
```

The administrator’s inventory had just shown the guest running. The selected owner saw it offline. Either observation on its own could lead to a bad decision. Starting the guest again could put a second process in competition for the same disk.

I added **17 Debian VM session diagnosis and owner recovery** under **Physical host**. The resource menu also runs this check automatically. I confirm the host, choose the settings owner and match the VM UUID. Then I read three parts of the report together.

1. **Registration.** Do both accounts point to the same settings file? Which account lists this UUID as running?
2. **Process.** Which Linux UID owns the matching VM process? The presence of a VirtualBox session manager alone tells me very little about a specific guest.
3. **Service.** Which user is configured in systemd? What state did the unit report, and does the process belong to its control group when that information is available?

On a later check, both inventories said the guest was off. A matching headless process still existed under root. The service journal showed a timeout while the helper waited for confirmation. That explained the failed service status, but it left the guest’s actual state unresolved.

I added the follow-up checks to the same menu. It finds the current processes, reports their state and age, and lists open virtual disks, settings files and VM logs for the matching process. It also summarizes recognized events from the last 25 service journal entries for this boot. I no longer have to copy a PID from an earlier SSH session.

Back on my usual workstation, I can now open `./start.sh` and choose **3 Trusted client → 4 Guest availability**. The prompts cover SSH, the Webmin HTTPS page and each hosted application. I can ask for expected page text so a maintenance page returning HTTP 200 doesn’t give me false confidence. Those checks tell me what users can reach. The host still has to establish who controls the VM.

Two registrations can coexist while only one account runs the guest. If that’s the intended owner and the checks agree, there’s nothing to move. If the evidence is incomplete or contradictory, the wizard stops.

For a running guest, the helper can offer a handoff. Root must be the only account running the matching VM, and the non-root settings owner must have the same VM registered and report it powered off. With the service checks satisfied, the wizard offers a handoff. Pressing Enter leaves the VM alone.

I’d schedule downtime and check a tested backup and console access before typing `HANDOFF` followed by the displayed UUID. The script checks the process again, saves a settings copy and requests a graceful shutdown through the running account. It waits for both accounts to report poweroff and checks that the process has exited and released the disks. It can then start the guest under the intended owner and verify the new session. If a check fails, the VM may stay off.

The handoff ends there. I’d test SSH and the application before reopening the resource menu. The later audit identified a root-owned process, but neither account reported a running VM. That rules out the automatic handoff until the evidence agrees.

## How I’d stop a guest that still holds its disk

A process ID in a terminal transcript goes stale. I don’t want to paste it into a shutdown command an hour later. The [guarded power menu](../../.agents/skills/onprem/virtualbox-operations/README.md#guarded-shutdown-restart-and-cpu-change) opens through **Physical host → 18**. It finds the process again, checks the VirtualBox executable and startup UUID, and verifies that its open files match the guest’s actual virtual disks.

When I’m already at the CPU prompt, I can press **B** to return to the resource list for that guest or **M** to choose another role. The launcher shows the current menu path. **R** at role selection takes me back to my last role in this session. Reopening a paused workflow asks for fresh details and approvals.

I use the same visual cues across the launcher, setup tools and nested menus. On Debian, **17 🔐** opens session recovery and **18 ⚡** opens power controls. A **🔹** marks a selectable VM or partition.

Each power action now has its own icon. The menu reads **1 🛑 Stop**, **2 🔄 Restart**, **3 🔧 Change vCPUs and restart**, **4 🟢 Start**, **5 🚨 Hard power-off**, **6 ⚠️ SIGTERM**, **7 ❌ SIGKILL** and **0 🔙 Cancel**. I use the numbers to select an action. The emergency choices stay highlighted because an abrupt stop can lose guest data.

If the normal owner controls the VM, the script requests ACPI shutdown. In the case I saw, both inventories said poweroff. For that case, the new workflow can use an existing trusted SSH connection from the host. It checks the guest’s hardware UUID and rejects the physical host name before asking Linux to power off. If the identity is uncertain, it stops there.

A password login worked from my terminal even though the automated key check failed. The power menu now offers interactive SSH and sudo alongside key-based automation. The guest preview shows the login, hostname, hardware UUID, CPU count, memory and root filesystem usage. A broken pipe during shutdown leaves the outcome uncertain. I’d use **Physical host → 17** to verify process exit and disk release before changing anything.

For the four-CPU trial I’d choose **3** in that menu, review the two-to-four proposal and decide on a backup. The first approval covers shutdown. Only after the process exits and the disks are released does the wizard ask me to approve the edit and restart. On the SSH path it checks the guest’s visible CPU count again after boot.

The emergency options are deliberately separate. Cutting virtual power or terminating a VM process can corrupt a database. The script never escalates after a timeout. It binds any approved signal to the verified process using a Linux PID descriptor, so a reused process number can’t redirect it. After a forced stop, I’d reassess recovery before starting anything. I’ve exercised the sequence in tests with simulated VM and SSH calls. I haven’t used it to terminate the production guest.

## Why the owner still couldn’t open the VM after shutdown

After the SSH connection closed, the headless process disappeared and the disk check showed no holders. The guest’s directory and virtual disk belonged to the expected account. The current `.vbox` file belonged to root and had mode `0600`. That explained why the intended owner couldn’t read the settings.

I added the checks to **Physical host → 17**. The report shows permissions and ownership alongside the account’s actual read access. The helper checks both registrations, the running list, service state, VM processes and open files before offering a repair.

I’d verify the file and proposed owner before typing `REPAIR` followed by the displayed UUID. The helper repeats the checks and changes just that settings file. It keeps mode `0600`, tests access as the intended owner and repeats the offline audit. The VM stays off so I can review the result before choosing **16** for the CPU change.

## Read the preview before choosing a resource

The preview shows the name, UUID, power state, configured guest OS, vCPUs and RAM. It also lists the attached hard disks by controller and port, plus each enabled network adapter’s model, mode and cable state. For a bridged adapter I can see the host interface.

Three storage numbers are easy to confuse. Imagine a virtual disk with 100 GiB of capacity and an image occupying 15 GiB on the host. I still don’t know how much space is free inside the guest. A small root partition could already be full. I’d check the filesystem that holds the application data before deciding to add storage.

If VirtualBox can’t report a disk size, the preview says `unknown`. A mismatch between the live and saved disk identities stops the workflow. If anything else looks wrong, **0** takes me back without changing the VM.

## Ask for four in total

My last inspection showed two vCPUs and 16 GiB of RAM on a host reporting eight CPUs. At **Which resource do you want to change?** I choose **1 vCPUs** and enter **4**. The prompt takes the new total. Here’s the proposal I expect.

```text
Proposed vCPU change: 2 -> 4
```

The wizard checks the CPU range available to the process, I/O APIC and CPU hot-plug settings. It checks the managed boot service when present and checks access to the settings and disks. For a running guest, it also checks ACPI and looks for KVM conflicts that could prevent VirtualBox from starting again.

That last check matters on this host. After an earlier physical reboot, the boot service tried to start the VM while another hypervisor held VT-x. I’d rather discover that risk while the application is still serving requests.

## Decide how much downtime to buy

Once the checks pass, the wizard asks a question that used to live in a separate backup menu.

```text
Create a full VM backup before this change? [yes/no, Enter cancels]
```

**Yes** means I’m budgeting time to copy the VM directory and verify the archive. After I approve the proposed change with the displayed `APPLY <UUID>` phrase, the [guided backup](../../.agents/skills/onprem/virtualbox-operations/README.md#run-the-guided-inspection-and-backup) asks me to choose a separate eligible ext4 partition. Mounting, allowing writes and stopping the selected VM have their own confirmations.

For this CPU change, the guest can stay off from the start of the copy until the new settings are verified. The helper compares the archive with the offline source and rechecks SHA-256. A cancellation or failed verification stops the change. A failure after shutdown can leave the VM off, so I check its state before retrying.

**No** skips the new archive. I’d choose it only if I already had a tested backup recent enough for the data I could afford to lose. The wizard still saves the VM settings before editing them. That XML can tell me the old CPU count. It can’t recover a database.

**Enter** cancels before shutdown. I can use that exit if I discover that the available maintenance window is too short.

The Debian backup covers a dedicated VM directory with ordinary local VDI files. External data and host services need their own recovery plans. Snapshot chains require a different backup method. A successful checksum is one step toward recovery. I still need to boot an isolated copy and check the application data.

## Is it copying, checking or waiting for me?

Those three states deserve different treatment over SSH. I can leave a large copy running. A prompt for a disk UUID needs my attention. And if the archive comparison fails, I need to check the guest before I do anything else.

The launcher now uses bold menu numbers and section headings. On a compatible terminal, a yellow **⚠ Review** draws my attention to a decision. A red **❌ Stopped** tells me to check what happened. The text remains readable when my SSH client can’t display an icon.

During a backup I watch the label beside the spinner. It changes from writing the archive to comparing it with the offline VM. The elapsed time helps me keep track of the maintenance window. For the SHA-256 pass, the script knows the file size, so it can show a measured percentage. Here’s an illustrative frame.

```text
[##########----------]  50% Calculating SHA-256  42s
```

Halfway through reading the file tells me nothing yet about whether the checksum matches. I wait for **✅ SHA-256 verified**. I still need a restore rehearsal to establish that I can use the backup.

Package setup shows its current stage and lets the installer handle its own questions. If I’m recording a terminal session, I use `VBOX_PLAIN=1 ./start.sh`. If I just want a stationary display, I use `VBOX_NO_SPINNER=1 ./start.sh`. The [terminal options](../../.agents/skills/onprem/virtualbox-operations/README.md#terminal-display-and-progress) also cover fonts that can’t display the icons.

## What happens while the guest is off

The wizard rechecks the target before shutdown, confirms the VM has powered off and checks that its disks are released. It saves the configuration, applies the new count and reads the settings back. If the guest was running, it starts it again and checks the count once more. A VM that started out powered off stays off for a CPU change.

If an offline settings change fails, the wizard attempts to restore the prior values while the VM is still off. A later startup failure needs investigation. I’d inspect the owner’s VM state and service journal before trying another start.

## The same menu handles RAM, networking and storage

I’d leave all three alone during the CPU trial. If I changed them together, I’d lose the chance to learn which change helped.

- **2 RAM** accepts a new total in MiB. For example, 16 GiB is 16,384 MiB. Before reducing it, I’d check the application’s peak memory use.
- **3 Network adapter model** changes the emulated hardware or selects VirtIO. **4 Network attachment** switches between NAT and a host bridge. I’d verify guest driver support and keep a console open because either change could interrupt SSH.
- **5 Add data disk** prepares a new ext4 image, converts it to a dynamic VDI and expands the SATA controller if necessary. After restart the guest helper mounts the disk under `/mnt/<name>` and records its filesystem UUID in `/etc/fstab`.
- **6 Unmount and detach** removes a managed mount and retains the disk as a `.vdi.offline` file. It still occupies host storage. **7** reattaches that disk, and **8** repairs the persistent mount on an attached disk.

Storage automation needs a running Linux guest, a trusted SSH connection, existing noninteractive sudo access for Python and a readable guest hardware UUID. The helper checks that identity before touching the mount. It formats only a newly created image on the host. The [storage prerequisites](../../.agents/skills/onprem/virtualbox-operations/README.md#available-resource-operations) also cover the SATA layout and guest tools. I’d stop application writes before removal. A busy mount blocks detachment.

There’s a scheduling wrinkle with removal. If I request a fresh backup, the guest has to start again after the copy so the helper can unmount the filesystem inside Linux. Detaching the disk then takes another shutdown.

## How I’d compare two CPUs with four

I’d open `./start.sh` on the Debian host, choose **1 → 11**, select the running guest and choose **3 📈 VM health dashboard**. **1 All checks** gives me a five-second guest sample followed by a host sample while it measures latency. I’d save the private HTML report and repeat the run under a comparable workload after the CPU change.

The individual checks help narrow down a pause. **2 Network** shows throughput, drops and errors. **3 Latency** separates TCP connection time from the wait for an SSH greeting. **4 Disk I/O** shows how much work the disks completed and how long requests took. **5 CPU** separates busy time, I/O wait and steal. **6 Memory** shows available RAM and swap usage.

I’d compare the numbers on the graphs. Each throughput or latency row scales to its own peak, so equally tall bars can mean very different speeds. An idle disk has no completed requests to time. I’d repeat that check while the application is doing real work.

## What would convince me to keep four?

I’d first confirm the new count through **Physical host → Inspect one registered VM**. From my usual workstation I’d open the launcher and choose **Trusted client / workstation → Application checks only** to check SSH, Webmin and an application page with recognizable content.

Then I’d repeat the 30-process benchmark from the original investigation under comparable load. I’d record several SSH greeting times and how quickly the application completes a representative job while other users are active. Four vCPUs would earn their place if the job finished sooner without bringing back the long pauses.

If responsiveness regressed, I’d reopen the same resource menu and choose **9 Undo last CPU, RAM or network change**. I’d check that the proposal returns the guest to two vCPUs before approving another maintenance cycle. Undo covers the latest matching settings change. Disk recovery has its own reattach and restore paths.

I’ve verified the two-vCPU inventory on the running server. The earlier standalone production backup also passed its archive comparison and checksum check. The integrated change workflow has been exercised with simulated VirtualBox and SSH calls, and a disposable ext4 image was converted to a VDI. The four-vCPU production trial and an isolated restore are still ahead.

---

[LGPL v3 or later](../../LICENSE) · [Incorporated GPL v3 terms](../../COPYING)

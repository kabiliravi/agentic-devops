# Why I cut a Debian VM from eight vCPUs to two

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

*SSH took seconds to say hello. The most useful test I ran was a program that does nothing.*

I had already tried giving my slow Debian server more CPU. It had four virtual CPUs, and I bumped it up to eight, one for every physical core in the host. Webmin still stalled. Sometimes I could open an SSH connection and wait long enough to wonder whether I’d typed the wrong address.

I suspected the VirtualBox bridged adapter. The guest was counting thousands of dropped packets, and I was considering a switch to NAT. That would have meant moving a public IP, setting up port forwarding, and resolving conflicts with services on the host.

Before touching the network, I wanted to answer one question. **Would the VM still be slow if the request never left it?**

*I’ve changed the account names, hostnames and addresses in the examples. The timings are from the original diagnostic runs.*

## The connection was fast. The greeting took 17 seconds

The physical machine was a Dell PowerEdge 2950 with two Xeon X5460 processors. Both the host and guest ran Debian 13. The guest had 16 GiB of RAM, and VirtualBox bridged its emulated Intel PRO/1000 adapter to a gigabit Ethernet port.

For the examples, I’ll call the host `cedar-hv` and the guest `birch-vm`. A typical login from the host looked like this.

```bash
ssh labops@192.0.2.42
```

Instead of measuring the whole login, I timed two events separately. First, how long did it take to establish TCP? Then, how long did it take for the SSH server to send its greeting?

In one test, TCP connected in **37 milliseconds**. The SSH greeting arrived **16.874 seconds later**. That delay happened before I entered a password.

I repeated the greeting test from inside the guest, connecting to its own loopback interface.

| Where the client ran | First greeting wait | Second greeting wait |
| --- | ---: | ---: |
| Physical host, through the bridge | 16.874 s | 14.552 s |
| Guest, through loopback | 14.528 s | 13.926 s |

The second row changed my plan. I could reproduce almost the entire delay without sending a packet through the physical NIC or the VirtualBox bridge. I kept the bridge and the guest’s public IP in place.

## A busy guest on a host with spare capacity

During one slow interval, the guest had roughly 32 runnable tasks competing for eight vCPUs. It spent about 70% of its CPU time in the kernel and had almost no idle time. Meanwhile, the physical drive holding the virtual disk averaged about 2.4% busy over a 15-second sample.

I still had reasons to investigate storage. Some disk flushes were slow. But that sample gave me little evidence of sustained disk saturation, and moving a production VM to another drive would have introduced another variable.

Webmin also deserved a closer look. In a later comparison, its service used about 0.625 CPU cores with the dashboard open and almost none after I closed the tabs. That gave me a practical way to vary the workload. It didn’t establish why ordinary operations inside the VM could take so long.

The VirtualBox log offered another clue. I counted 478 warnings about the timer giving up on catching up. The processor supported VT-x, but VirtualBox reported that Extended Page Tables were unavailable. I treated those warnings as a reason to test the VM’s CPU configuration. Adding up the warnings wouldn’t tell me how far the guest’s wall clock had drifted.

## My most useful benchmark ran /bin/true

I ran the same short Python program on the host and inside the guest. It launches `/bin/true` 30 times, waiting for each child to finish. There’s no application logic, database query or network request in the loop.

```python
import subprocess
import time

start = time.monotonic()
for _ in range(30):
    subprocess.run(["/bin/true"], check=True)

print(f"30 launches took {time.monotonic() - start:.3f} seconds")
```

The host finished in **0.027 seconds**. The guest took **8.544 seconds**.

That’s a narrow benchmark. It includes process creation, executable loading, scheduling and cleanup. It’s particularly useful here because it gives me something repeatable to measure even when the dashboard is closed.

## I changed the CPU count first

I shut down the guest normally and reduced it from eight vCPUs to two. I left the RAM, virtual disk, IP address and Intel adapter alone.

There was a complication. Two Linux accounts had the same VM registered. One VirtualBox session had reported the machine powered off while SSH was still responding. Later, the account that saved the CPU change reported an aborted state, even though the previous VM log ended in a clean shutdown.

Before starting the VM again, I matched its UUID, settings file and owner, checked for another VM process and an open disk, and saved a copy of the configuration. I then started it headless under the account that owned the current settings.

Here’s how the benchmark changed over the next few runs.

| Guest configuration | Time for 30 launches |
| --- | ---: |
| Eight vCPUs, Intel PRO/1000 | 8.544 s |
| Two vCPUs, Intel PRO/1000, first run | 0.435 s |
| Two vCPUs, Intel PRO/1000, repeat | 0.329 s |
| Two vCPUs, VirtIO, first run | 0.402 s |
| Two vCPUs, VirtIO, repeat | 0.267 s |

**Most of the improvement appeared before I changed the network adapter.** The first two-vCPU run was already about 20 times faster than the eight-vCPU sample.

The last sample was 32 times faster than the first. That’s a comparison of two benchmark runs. The workload varied, the guest restarted, and I switched to headless execution. I can’t assign the entire improvement to the CPU count, or promise that two vCPUs will suit another server.

## What VirtIO changed, and what I still watch

Once I’d measured the two-vCPU configuration, I verified that the guest had the VirtIO network driver. During a separate shutdown, I switched the adapter model while preserving the bridge and MAC address. I kept console access available in case the guest renamed the interface.

The first SSH greeting after that change still took **7.433 seconds**. The next took **54 milliseconds**. Had I stopped at either number, I could have told two very different stories.

In a later run, both bridged greetings arrived in under 85 milliseconds. The two loopback greetings took 95 and 215 milliseconds. The current VirtualBox log showed no catch-up warnings at that point, but the observation window was much shorter than the original run.

I kept VirtIO. I also kept watching the guest’s receive drops. The counter continued to rise even when SSH felt responsive. A cumulative drop counter alone couldn’t tell me whether any of those packets belonged to my SSH session.

## Making the recovery repeatable

I found two operational issues worth fixing while I was there.

First, other local users could write to the virtual disk. After checking ownership, I restricted the private VDI to mode `0600` and its dedicated directory to `0700`. On a shared server, check which backup or monitoring accounts need access before doing this. A configuration backup won’t recover a damaged virtual disk.

Second, I wanted the VM to come up without a desktop login. I enabled a per-VM systemd service to start it headless under the selected owner and request a graceful ACPI shutdown when the host stops. I verified the installed unit and boot link. The real test would come when I rebooted the physical server.

I turned the workflow into [VirtualBox Operations](../../.agents/skills/onprem/virtualbox-operations/README.md). It compares the bridge and loopback paths, checks ownership, and guides reversible CPU and NIC trials. Its [agent instructions](../../.agents/skills/onprem/virtualbox-operations/SKILL.md) explain where to stop for approval.

From the repository root, I start with the read-only checks.

```bash
cd .agents/skills/onprem/virtualbox-operations
./start.sh
```

As the VM owner, I choose **Physical host**, then **Debian owner diagnostics and network trials**. In that submenu I select `1` for the host sample and reopen it for `2` to compare SSH and process timing. The scripts prompt for the target details.

## Would I give the guest four CPUs again?

I’d test it. The eight-to-two comparison told me that a smaller VM could run this workload well. It left a practical question open. Could four vCPUs handle more concurrent work without bringing back the long SSH greeting?

I tried **Inspect one registered VM** twice while preparing that experiment. Both times the screen showed the same useful facts, a running guest with two vCPUs and 16,384 MiB of memory. Both times it sent me straight back to the main menu. I wanted to keep that exact VM selected while I decided what to change.

The Debian host menu now offers `CHANGE` after inspection. It carries the UUID into a detailed preview, checks the owner and shows the disks and network adapters alongside CPU and RAM. I can leave with **0** or pick one resource. If I select four vCPUs, the wizard shows the change from two to four and asks whether I want a fresh offline backup.

When I tried that route on the live server, I didn’t reach the CPU prompt. The first inspection showed a running guest. The account that owned the settings saw it offline. The script found an active VM process and stopped. The two-vCPU setting stayed in place.

That’s a useful distinction when reading the transcript. I had verified who owned the settings file. I still needed to identify who owned the running process. I added a [session check](changing-virtualbox-resources-from-the-terminal.md#when-two-accounts-disagree) that compares those two facts before offering a change.

I wrote up [the four-vCPU trial and its rollback plan](changing-virtualbox-resources-from-the-terminal.md) separately. The numbers earlier in this article still describe the original experiment. I haven’t measured the proposed four-vCPU configuration yet.

## How I picked up my Codex session after rebooting the physical server

I was running Codex CLI on the same machine I needed to reboot. When I logged back in, I wanted to know whether the VM had started on its own.

**Before rebooting**, I saved a short handoff in a private file outside the repository. I included the session ID, the last confirmed result and the next check. Here’s a shortened example.

> The guest shut down cleanly, the disks were released and the boot service was enabled. After reboot, check the current boot journal and the VM owner’s running list. Don’t start the VM manually. That would spoil the autostart test.

**After rebooting**, reconnect over SSH with the same Linux account you used for Codex. Return to the directory where you started the session. If you set a custom `CODEX_HOME`, use the same location again. Then open the [Codex CLI](https://developers.openai.com/codex/cli/features/) session picker.

```bash
codex resume
```

Choose the conversation you were working in. If it’s missing, try `codex resume --all` to include other directories. If you know it was your latest session, `codex resume --last` skips the picker. With a saved ID, you can go straight to the conversation by replacing `SESSION_ID` in this example.

```bash
codex resume SESSION_ID
```

Resuming brings back the conversation. The server’s state can change while you’re away. Here’s the first prompt I’d use in the resumed session, or in a fresh one with the private handoff if the original session is unavailable.

> Use read-only checks. Confirm when the host booted, inspect the VM service journal for this boot and check whether the guest is running under its owner. Tell me what happened before making any changes.

In my case, the pre-reboot check had passed. After reboot, the journal showed that VirtualBox had tried to start the guest and failed with `VERR_VMX_IN_VMX_ROOT_MODE`. KVM was loaded with `enable_virt_at_load` set to `Y`. That gave me a specific lead to investigate before touching the guest again.

## The guest started once I released VT-x

The boot service had done its job far enough to expose a second problem. VirtualBox couldn’t get hardware virtualization. I checked the physical host from a root shell because a restricted Codex session could see only a few processes. An empty process list there would have been misleading.

In the physical host menu, I choose **Debian post-boot and KVM audit**. I type `KVM` for the host-only check, then reopen the audit and press Enter for the full check.

The first looks for KVM device handles and possible hypervisor processes. The second also checks the current boot journal, the service owner and the VM’s actual state. I found no active KVM users. I also checked for configured guests, services and scheduled jobs.

With the guest powered off, I temporarily unloaded the Intel KVM module and retried the existing systemd service. VirtualBox started the guest under its usual account with two vCPUs, 16 GiB of RAM and the VirtIO adapter bridged to the original interface. The service reported `active (exited)`. The guest UUID appeared in the owner’s running list. That second check mattered because the startup service finishes once it has launched the VM.

I left hardware virtualization enabled in the BIOS. On this kernel, [KVM can acquire virtualization resources when a guest needs them](https://docs.kernel.org/admin-guide/kernel-parameters.html). My proposed persistent setting is `options kvm enable_virt_at_load=0`. A KVM guest could still compete with VirtualBox if I started both.

## The backup I needed before the next reboot

One line in my maintenance checklist stopped me. Could I restore the guest if the next change went wrong?

I had saved copies of the VM settings. Those files could tell me how many CPUs I’d assigned. They couldn’t bring back a database on the virtual disk. I added a [guided offline backup](../../.agents/skills/onprem/virtualbox-operations/README.md#back-up-a-vm-to-another-disk) before going any further.

The host confirmed that the third partition was unmounted. Its label said `ext3`, but its filesystem type was ext4. I used the filesystem UUID to identify it. Writing to an empty mount directory could have filled the system disk.

I created a mount point and inspected the partition with `ro,noload,nodev,nosuid,noexec`. The [ext4 documentation](https://www.kernel.org/doc/html/latest/admin-guide/ext4.html) explains why I used `noload`. Even a read-only mount can replay the journal. My mount report displayed `norecovery`, another name for the same option.

| What I measured | Result |
| --- | ---: |
| Space available on the backup filesystem | About 869 GiB |
| Existing directory named `vm` | 22 GiB |
| Production VM directory on the source disk | 11 GiB |

That 22 GiB directory changed my plan. I didn’t know what was in it or whether I could restore it. I left it alone. The production directory’s 11 GiB figure came from `du`. Sparse virtual disks can have a much larger logical size, so the backup helper uses the logical file sizes and adds a reserve before offering a destination.

## Turning the disk inspection into one guided command

I put those manual steps into the [backup guide](../../.agents/skills/onprem/virtualbox-operations/README.md#run-the-guided-inspection-and-backup). From an administrator shell on the host, I run `./start.sh` and choose **Physical host → Debian guided disk inspection and backup**.

The guide offers to run tests, checks the selected VM and shows the disk choices. It recognizes an existing inspection mount. For an unmounted partition it asks before creating the mount point and mounting read-only. It then lists the top-level entries, including hidden ones, and measures the directories on both disks.

I can finish at the inspection prompt with the disk still read-only. To write a backup, I have to confirm the device. The guide unmounts it, checks the UUID and filesystem state again, then mounts it writable. The mount lasts for the current session without changing the host’s startup configuration. The VM stays online through this step.

The disk’s top directory belonged to the VM owner and had mode `0700`. Changing ownership recursively would have affected the existing files. The helper accepts that private directory for the selected owner and keeps new archives in a separate administrator-owned folder. I still want an independent copy because the owner of the parent directory can rename a folder inside it.

For this VM I chose a cold backup. That costs downtime while the guest shuts down, the files are copied and the archive is checked. The tradeoff is that I can compare the archive against a disk that has stopped changing. The helper supports a dedicated directory with ordinary local VDI files. Snapshot chains and external disks need a different plan.

During an approved maintenance window, typing `BACKUP` brings up a separate confirmation that includes the VM UUID. It requests a graceful shutdown, checks disk release and archives the directory under the VM owner’s account. Each run gets a private folder. An example looks like this.

```text
VirtualBox-Backups/
  <VM-UUID>/
    2026-12-14T073000.000000Z/
      vm.tar
      SHA256SUMS
```

A folder ending in `.partial` is unfinished. After the archive matches the source, the helper records its checksum and finalizes the timestamped folder. The guide also offers to restart the guest and recheck the checksum. For a later recheck, I can select the completed timestamp in the recovery menu and choose **Verify SHA-256 integrity**. The real recovery test is to restore a copy on an isolated host, disconnect its network adapters and check the data and applications. I also need a way to reach the physical console if Debian fails to boot.

## The first production backup

The guide estimated 11.71 GiB including the reserve. I selected the separate disk, confirmed the shutdown and waited for VirtualBox to report the guest powered off. The archive matched the source. Then I mistyped `START` over SSH from my Mac. The Delete key echoed `^?` and the arrow keys left escape sequences on the line. Control-U cleared the input, and I could finally type `START`.

The owner’s running list confirmed the original VM had started again. I ran `VERIFY` to read the archive a second time. Its SHA-256 matched, and I detached the backup disk. I’ve since added line editing and retries to the guide so a mistyped restart confirmation gives me another chance.

That run answered two questions. The archive matched the powered-off source, and I could read it back after restarting the guest. I still need to boot an isolated copy and check the applications and data.

That first run also changed what I wanted to see over SSH. A quiet terminal during a cold backup can mean the archive is still being written, or that the script is waiting for me to type something. The current launcher uses bold prompts, a spinner with elapsed time for copying and comparison, and a byte counter rendered as a progress bar during hashing. I keep the saved report in plain text. I described [how to read the progress display](changing-virtualbox-resources-from-the-terminal.md#is-it-copying-checking-or-waiting-for-me) in the follow-up.

## What I changed after reading the shutdown log

During a shutdown, the service sent the ACPI request and then failed while asking VirtualBox for the guest state. The journal showed `VBOX_E_INVALID_OBJECT_STATE`. That left me with an awkward question. Had the guest failed to shut down, or had I lost the console while it was closing?

The updated helper sends the power-button request once. If that specific error appears during a shutdown poll, it retries the read within the original three-minute deadline. It still requires confirmation that the guest powered off. On timeout it stops and asks for a console check. I tested that behavior with simulated responses. An existing systemd installation uses its own copy of the helper, so updating the checkout alone leaves the installed service unchanged.

The [follow-up on guarded shutdown](changing-virtualbox-resources-from-the-terminal.md#how-id-stop-a-guest-that-still-holds-its-disk) covers the harder case where neither VirtualBox inventory can see the running process. I added a guest identity check over SSH and a separate approval for the CPU change. A timeout leaves the decision with the operator.

## What did the restart actually prove?

After the backup I had two pieces of evidence. VirtualBox listed the guest as running, and the archive’s checksum matched. A customer could still be looking at an error page. I added a [client-side health check](../../.agents/skills/onprem/virtualbox-operations/README.md#check-application-health-after-a-restart) to answer a different question. What could I reach from the machine I normally use?

```bash
./start.sh
```

On the workstation I choose **Trusted client / workstation → Application checks only**. The tool tries an authenticated SSH command, checks Webmin over HTTPS and lets me enter each site and application endpoint. For a website I can supply a few words I expect to see. That matters when the server returns a perfectly valid HTTP 200 for a maintenance page.

For PostgreSQL or MySQL I select an existing client profile and the tool runs `SELECT 1`. That tells me whether the database can execute a query. I still want to see a recent record in the application. The summary counts skipped categories separately so an untested database doesn’t quietly turn into a green check.

## A rehearsal that leaves the running guest alone

I also added a [recovery menu](../../.agents/skills/onprem/virtualbox-operations/README.md#rehearse-a-restore-without-starting-a-vm). It starts with the backup disk detached, just as I left it after the first successful run.

From the physical host menu I choose **Debian restore rehearsal menu**.

The menu lets me identify the partition by UUID, mount it read-only and choose a timestamp. Before I spend any disk space, I can check the checksum and preview how large the extracted files could be. A sparse virtual disk can take up much more space when restored.

After confirmation, the helper creates a fresh private directory for the rehearsal. It compares the extracted files with the archive and checks that the VM settings refer to the disk identities it found. An old absolute path in a settings file could still point to live storage. That’s why the helper never registers the saved VM.

I tested the backup writer and restore reader together using a disposable sparse disk with a sample VDI header. The test recovered the same bytes. I also tested damaged archives, duplicate paths, links and a mismatched disk identity. Those exercises tested the tools. The production restore still needs its own run.

The final menu steps prepare a private checklist and disk hashes for a separate test host. I’ll create a fresh VM there, disable networking and shared folders, and boot copies of the recovered disks. That’s where I can check the guest filesystem and see whether the application data is current without putting a second copy of the server on the production network.

## One command from my Mac

The hardest part of the runbook was remembering which terminal I was in. From my Mac, an SSH test measured the path a user takes. Inside the guest, a loopback test removed most of that path. On the physical host, the account I chose determined which VMs I could see.

I renamed the skill [VirtualBox Operations](../../.agents/skills/onprem/virtualbox-operations/README.md). I wanted one command I could remember on my Mac. From the extracted skill directory, I run it without arguments.

```sh
./start.sh
```

The launcher checks Python before it opens the main menu. If Python is missing, I can review the proposed installer and approve it. The **T** menu checks the tools on the machine in front of me. **G** lets me clone the repository, review changes or update a checkout. Publishing to GitHub needs a separate confirmation.

On my Mac I choose **3** for the trusted client, then **2** for the complete diagnostic run. If I only need to check the applications after restarting the guest, I choose **3** for the client role and then **3** for application checks. On Windows I would run `.\start.bat` from PowerShell or `start.bat` from Command Prompt. With Python installed, both open the menu directly even when PowerShell blocks script files.

The first pass checks Python and the local tools. I can choose an existing SSH key or allow OpenSSH to prompt for my login in the terminal. With my approval it sends a small read-only Python probe over my existing SSH connections to the host and guest. No agent stays behind. I use the VirtualBox owner’s login for the host. That detail matters because running the inventory under a different account once gave me a misleading view of the server.

The host probe reports registered and running VMs. The guest probe samples local listeners and times three Python processes. That timing is a quick check on the current machine. My original 30-process benchmark used a different executable, so I keep those measurements separate.

If the terminal closes halfway through a service check, I reopen the client menu. A private file under `~/.agentic-devops/virtualbox-operations/` remembers the role, step and health category. I enter connection details again. Missing or damaged progress triggers fresh diagnostics. An interrupted shutdown gets a state check and a new decision before anything runs again.

## From an empty VM to retirement

I kept the host operations in a separate menu. For a new machine, I choose a guest profile advertised by the installed VirtualBox CLI, supply matching media and review CPU, memory, disk space and networking. If an installer needs me to click through a desktop, it isn’t ready for this workflow. The headless choices are a prepared disk, self-installing media or a supported unattended install.

### How I would build a fresh Debian test guest on Windows

A fresh guest would let me test the installer without touching the production VM. It would tell me very little about the original slowdown until I reproduced the workload and measured the same operations.

From **1 Physical host**, I would choose **3 Create a headless VM**, then **Debian and derivatives** and **Debian**. One Windows issue used to stop the wizard here. VirtualBox 7.2.22 printed `ID / Description: Debian_64 -- Debian (64-bit)` on one line. The picker expected two lines. It now understands both layouts.

Choosing **Find versions online** reads the [Debian release index](https://cdimage.debian.org/debian-cd/) at that moment. I would accept the current netinst image and `Debian_64` on an x86-64 host, then choose a folder such as `D:\ISOs`. The wizard can stop after verifying the ISO. That gives me a chance to check the media before allocating a disk.

For a small test guest, the suggested settings are two vCPUs, 2,048 MiB of RAM and a 32 GiB dynamic disk. I would allow outbound NAT for the network installer, review `debian-vm.localdomain` and `vmuser`, and enter distinct temporary user and root passwords at the hidden prompts. The installer can retain credentials, so I would protect the files and rotate both passwords after setup.

If I accidentally enter the same password twice for different accounts, the wizard asks me to replace just the administrator password. If I close the terminal, **H Job history** lets me search for the unfinished VM and reopen its settings. I still have to confirm the target and enter both passwords again. The [saved draft](../../.agents/skills/onprem/virtualbox-operations/README.md#job-history-and-saved-drafts) lives under my home directory and includes the ISO path and checksum. Once registration has been attempted, I would inspect the UUID before doing anything else.

The three prompts mark different decisions. `DOWNLOAD` saves the image. `CREATE debian-vm` registers the guest and creates its disk. VirtualBox then previews the unattended setup. Only `INSTALL` starts the installer headlessly. If I stop at the preview, I have a powered-off VM to inspect. After a start, I still need to check that Debian boots from disk and that the services I care about respond.

The [installation guide](../../.agents/skills/onprem/virtualbox-operations/README.md#find-and-verify-a-guest-iso) lists other distributions, including Ubuntu with LTS first, and explains when to bring licensed or prepared media. Release lookup and profile selection were checked on Windows. This example describes a planned installation.

### Which host can run the guest?

There’s an important distinction on a Mac. I can use it as a trusted client without installing VirtualBox at all. If I use Apple silicon as the host, [Oracle’s Arm limitations](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/installation.html) affect which guests and installation methods I can use. Host capabilities still depend on the local VirtualBox build and drivers.

For retirement, I wanted time to catch a mistake. Unregistering a managed VM leaves its files in place. Quarantine moves them aside so I can recover them. Purging is a separate irreversible decision. The workflow checks a portable backup against the files and asks for the exact UUID and confirmation of a tested restore. My existing production VM is outside that managed directory, so these deletion options don’t apply to it.

I tested the portable paths with temporary files and simulated VirtualBox calls. My production backup used the Debian archive workflow described above. The next evidence I need is an isolated guest boot and a check of real application data.

## What remains to prove

I ran the `preview` action in the Debian KVM menu. The running kernel supported the option, and its early boot image contained the KVM module. The preview found no existing override. I stopped there.

Once recovery is tested, the planned `apply` step checks for package activity, saves the current initramfs, creates the module configuration and refreshes the image for the running kernel. The `verify` step checks the files on disk. A separate `rollback` action removes the unchanged managed setting and rebuilds the image. None of those operations reboots the host.

For the next approved reboot, I’ll choose **Debian pre-reboot readiness and graceful stop** to shut the guest down cleanly and check the startup unit. After the host returns, I’ll select `post-boot` in the KVM menu and run the full **Debian post-boot and KVM audit** before trying any manual start. I’ll check SSH, Webmin and the applications from the usual client. The production restore rehearsal, persistent change and unattended boot test are still ahead.

## The two checks I’d keep

If I had to troubleshoot this again, I’d run the loopback check and the 30-process test before changing a single setting. Those two measurements saved me from redesigning the network to fix a delay I could reproduce entirely inside the guest.

---

[LGPL v3 or later](../../LICENSE) · [Incorporated GPL v3 terms](../../COPYING)

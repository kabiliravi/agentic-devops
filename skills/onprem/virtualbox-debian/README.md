# VirtualBox diagnostics and repair on Debian

For maintenance, start with [a VM backup on a separate disk](#back-up-a-vm-to-another-disk).

Start with **action 1** on the physical host while the guest is running slowly. This checks the host network adapter and VirtualBox timing logs. Run **action 2** next to compare SSH through the bridge with SSH inside the guest. Both checks leave VM settings unchanged.

## One run after a manual CPU change

Use [the owner-aware launcher](scripts/002-auto.sh) on the Debian host when the VM was edited in another user's GUI or when you want to automate a trial. Start a host administrator shell.

```bash
sudo -i
```

In the root shell, run the following command from the repository root.

```bash
./skills/onprem/virtualbox-debian/scripts/002-auto.sh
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
cd skills/onprem/virtualbox-debian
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

Use `d` and type `DISABLE` to prevent future boot starts. This leaves the installed files and any active guest in place. For downtime, request shutdown separately via `s`. To re-enable, choose `b`. The companion skill `virtualbox-autostart` provides a separate read-only audit.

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

Copy the entire `virtualbox-debian` folder, including its templates, into the destination project's `.agents/skills/` directory. From the repository root, this example creates a fresh installation and stops if the destination already exists.

```bash
read -r -p 'Existing destination project directory: ' project
test -d "$project" &&
  mkdir -p "$project/.agents/skills" &&
  mkdir "$project/.agents/skills/virtualbox-debian" &&
  cp -R skills/onprem/virtualbox-debian/. "$project/.agents/skills/virtualbox-debian/"
```

Open the destination project in Codex and try this prompt.

> Use $virtualbox-debian to diagnose slow SSH on my Debian VirtualBox host. Start with read-only checks and ask before changing anything.

See [SKILL.md](SKILL.md) for the agent instructions. To run the simulated tests from this skill directory, use `python3 -B -m unittest discover -s scripts`.

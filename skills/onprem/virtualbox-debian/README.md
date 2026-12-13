# VirtualBox diagnostics and repair on Debian

Start with **action 1** on the physical host while the guest is running slowly. This checks the host network adapter and VirtualBox timing logs. Run **action 2** next to compare SSH through the bridge with SSH inside the guest. Both checks leave VM settings unchanged.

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

Use a root login on the physical host **only for VMs already registered to that account**. These actions use the standard root VirtualBox registry. If the VM belongs to another account, return to that account and avoid registering a duplicate. Keep a tested backup and an independent guest console available.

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

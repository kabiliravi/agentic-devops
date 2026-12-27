# Managing a Debian guest by physical host

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

Use the account that registered the VM. Run from the copied skill directory with Python 3.8+ and compatible VirtualBox 7.x host drivers. These examples are illustrative. Tests simulate VBoxManage. Check the [host and architecture matrix](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/installation.html) before installing or moving a VM.

## Windows first

Open PowerShell as the VM owner. Compare the host, account and UUID with your records before selecting a VM. For the default installation use these read-only checks.

```powershell
hostname
whoami
$vbox = Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'
& $vbox --version
& $vbox list vms
& $vbox list runningvms
```

Run `.\start.bat` in PowerShell or `start.bat` in Command Prompt. Use an approved script policy. If the list is empty, check the Windows profile and installation path before creating anything. Avoid WSL, a different administrator account and service accounts for this workflow. If startup fails, check the installed driver and virtualization compatibility with your administrator before changing Windows security or hypervisor settings.

## Unix hosts

Check `hostname`, `id -un` and `uname -m`. Run `VBoxManage --version`, `VBoxManage list vms` and `VBoxManage list runningvms` using the verified local executable. Launch with `sh start.sh`.

| Physical system | Check before using host mode |
| --- | --- |
| macOS | Use `/Applications/VirtualBox.app/Contents/MacOS/VBoxManage` if absent from PATH. Use Debian arm64 on Apple silicon and amd64 on Intel. |
| Debian and derivatives | Check `cat /etc/os-release`. With Python 3.9+ the additional Debian menu includes **16** for resource trials and **18** for guarded power. Check prerequisites before using those options. |
| Red Hat Enterprise Linux and derivatives | Check the release, `uname -r` and `lsmod \| grep vboxdrv`. Verify matching kernel modules and signing requirements. |
| Fedora | Recheck the running kernel and VirtualBox module after kernel upgrades. Stop on a missing driver. |
| CentOS and CentOS Stream | Verify support for the exact release and kernel. Avoid substituting a package built for another distribution. |
| FreeBSD | Check the [FreeBSD host guide](https://docs.freebsd.org/en/books/handbook/virtualization/#virtualization-host-virtualbox), `id -Gn` for vboxusers and `kldstat` for vboxdrv. Check `/usr/local/bin/VBoxManage` and port version. |
| NetBSD | Native hosting is unverified. Only use local mode with an independently validated port, drivers and CLI. Discovery also checks `/usr/pkg/bin/VBoxManage`. Otherwise use **4** for a [remote Unix host](../README.md#remote-physical-host-over-ssh-and-scp) or **3** for client checks. |

## Change one setting and verify

1. Choose **1 Physical host**, then **2 Inspect**. Match the UUID and state. Stop on missing registrations, unexpected locks or inconsistent inventory. Confirm console access, maintenance window, capacity, licensing impact and a tested independent backup.
2. If running, obtain explicit downtime approval and use **5 Graceful ACPI shutdown**. Wait for poweroff. Stop on timeout or saved state. **6** creates an eligible offline ZIP and **7** rehearses extraction. Verify guest data separately.
3. Choose **9 Offline CPU, RAM or adapter 1 cable change** (**19** with Debian extensions). Select the same UUID. Choose **1** for CPUs, **2** for MiB or **3** to toggle the virtual cable. Leave headroom for the host. Cable changes can cut SSH or expose services on the existing network. Attachment mode stays unchanged.
4. Record the old value privately. Enter at the approval prompt cancels. Approve only the reviewed change with the displayed UUID phrase. The helper checks the [VBoxManage](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/vboxmanage.html) settings again and verifies readback. It leaves the guest off.
5. With separate approval use **4 Start headless**. In Debian check `nproc`, `free -m`, `ip -br link` and `ip route`. Allow for guest overhead. Use main menu **5** for guest SSH health and **3 then 4** for service availability.

## Recovery

After an interruption inspect the same UUID before retrying. Check adapter 1 in VirtualBox Manager if uncertain. For a failed boot or lost access use the console, arrange an approved clean shutdown and reapply the recorded value with fresh approval. Verify readback, boot and applications again. Reverting settings cannot recover lost writes. Restore damaged data from a tested independent backup in isolation.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)

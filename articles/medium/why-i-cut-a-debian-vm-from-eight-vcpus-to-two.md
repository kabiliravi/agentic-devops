# Why I cut a Debian VM from eight vCPUs to two

*SSH took seconds to say hello. The most useful test I ran was a program that does nothing.*

I had already tried giving my slow Debian server more CPU. It had four virtual CPUs, and I bumped it up to eight, one for every physical core in the host. Webmin still stalled. Sometimes I could open an SSH connection and wait long enough to wonder whether I’d typed the wrong address.

I suspected the VirtualBox bridged adapter. The guest was counting thousands of dropped packets, and I was considering a switch to NAT. That would have meant moving a public IP, setting up port forwarding, and resolving conflicts with services on the host.

Before touching the network, I wanted to answer one question. **Would the VM still be slow if the request never left it?**

*I’ve changed the account names, hostnames and addresses in the examples. The timings are from the original diagnostic runs.*

## The connection was fast. The greeting took 17 seconds.

The physical machine was a Dell PowerEdge 2950 with two Xeon X5460 processors. Both the host and guest ran Debian 13. The guest had 16 GB of RAM, and VirtualBox bridged its emulated Intel PRO/1000 adapter to a gigabit Ethernet port.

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

I turned the workflow into two reusable skills.

- [VirtualBox on Debian](../../skills/onprem/virtualbox-debian/README.md) compares the bridge and loopback paths, checks ownership, and guides reversible CPU and NIC trials. Its [agent instructions](../../skills/onprem/virtualbox-debian/SKILL.md) explain where to stop for approval.
- [VirtualBox autostart](../../skills/onprem/virtualbox-autostart/SKILL.md) checks the systemd unit against the actual VM state. An enabled service and a running guest are separate things to verify.

From the repository root, I start with the read-only checks.

```bash
cd skills/onprem/virtualbox-debian
./scripts/001-start.sh
```

I select action `1` for the host sample, then run the launcher again and select `2` for the SSH and process comparisons. The scripts prompt for the target details.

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

If I had to troubleshoot this again, I’d run the loopback check and the 30-process test before changing a single setting. Those two measurements saved me from redesigning the network to fix a delay I could reproduce entirely inside the guest.

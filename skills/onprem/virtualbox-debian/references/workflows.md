# Extended checks and recovery

Use the launcher as the VM owner. Action `g` is for guests with a bridged first NIC. Choose the workflow before entering the guest details. Supply the short hostname, SSH username, guest IPv4 with prefix length, guest interface, loopback and absolute path to the disk on the host. Use ordinary identifiers and paths without shell metacharacters. This session uses private temporary scripts. Run the launcher again for another session.

| Choice | Purpose | Effect |
| --- | --- | --- |
| 1 | Guided idle CPU, Webmin, timing, SSH, HTTPS and storage checks | Select or skip each sample |
| 2 | Paired HTTP and disk activity | Requires a directly identifiable block device backing the disk file |
| 3 | Measure service CPU use with Webmin open and then closed | Read-only comparison |
| 4 | Webmin service controls | Choose 1 or 6 to inspect, 2 for an approved restart, 3 to lower CPU weight, 4 to undo, 5 to recover |
| 5 | Temporary NAT alongside the bridge | Choose maintenance in the nested menu |
| 6 | Basic host and HTTPS checks | Read only |
| 7 | Retrieve an existing completed report | Saves a local copy |
| 8 | Optional SSH key enrollment | Adds a public key to the guest |
| 9–11 | Copy guest scripts, connect and fetch the report | Writes to the guest home directory |
| 12 | Combined remaining checks | Reuses a temporary SSH connection |

## Evidence and limits

The desktop client and guest loopback are different paths. Time an actual client request too. Anonymous HTTPS probes skip certificate checks and only test the first response. They do not model an authenticated session. CPU usage can be workload-dependent. Compare equivalent durations with and without the suspected trigger. A high cumulative drop count requires a fresh delta.

## Recovery details

- Temporary NAT needs an unused second adapter, unused private test subnet, test address with a /24 prefix, guest gateway and free host loopback port 11000. Check host and guest routes for any overlaps. Enter the same test values on subsequent runs. Add offline, start normally, activate the test NIC with guest sudo and compare. Shut down before removing the test forward and disabling the adapter. Verify the original route on restart. Do not overlap CPU or VirtIO trials. After leaving this menu, rerun workflow 5 with the same inputs to continue.
- Webmin restart can interrupt administrative jobs. Use direct SSH. The guest schedules a recovery start first. If disconnected verify service state from the console. If approved, run `sudo systemctl start webmin.service` and check the listener. Lowering CPU weight is persistent and affects scheduling only during contention. Its undo removes only the unchanged managed drop-in.
- Before key enrollment confirm the public fingerprint and an alternative login. Record whether that key already existed. Remove only a newly added matching entry if reverting. Before copying manual helpers check for existing files under `~/fixing-vm/manual-004`. Preserve existing files. After retrieving the report remove only files created for this run if approved.
- Logs and trial records are stored per UUID under the operator's XDG state directory, normally `~/.local/state/vbox-repair`. Keep this directory until acceptance or recovery. Do not share XML backups or raw logs.

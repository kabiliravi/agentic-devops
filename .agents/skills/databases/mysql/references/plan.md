# MySQL setup and verification

## Development server targets

**M** opens the setup menu. Check the machine, active service, port 3306, existing
data and backup before proceeding. Use **N** for native installation locally or in
an SSH VM. Windows uses WinGet, macOS uses Homebrew, Linux uses configured package
repositories through APT, DNF or Zypper. Package availability depends on platform
and vendor support. Install only from verified repositories. Never substitute a
different database engine. Complete vendor initialization and configure authentication,
TLS and restricted listening addresses. **S** reviews a named service operation.

**D** uses the active Docker context and **O** uses Podman. Prepare an existing
protected root password file readable by the container. Check the printed command
and volume name before CREATE. The port is published on loopback. Verify readiness
with the database browser. Treat the root account as initialization access only.

**K** targets the displayed Kubernetes context and an existing namespace. Supply
a pre-provisioned Secret with a password key. Restrict pod network access first.
PREVIEW runs a server dry run. CREATE provisions a headless Service and one
StatefulSet replica with a 10 GiB claim using the default storage class.
Check rollout status and use an authorized tunnel or port-forward for local access.
This configuration has no high availability and can incur storage charges.

## Recovery

Stop only services or containers created by this run. Inventory partial resources
before retrying a failed deployment. Back up the data and preserve named volumes
and claims. With explicit approval remove only the new workloads and service.
Verify original service settings and listener state. Package removal does not
undo writes. Restore a tested backup to an isolated target before replacing data.

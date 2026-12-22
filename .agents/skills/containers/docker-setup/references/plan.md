# Disposable lab and recovery

Illustrative Linux procedure. Live changes have not been tested.

1. Snapshot a disposable Ubuntu systemd VM. Check snapshot restoration, available
   disk, package origins and versions with apt-cache policy docker.io docker-cli.
   Use trusted distribution repositories. Review apt-get --simulate install docker.io
   for conflicts. Do not mix distribution and vendor packages.
2. Run sh start.sh as the intended user. Choose D and T. If Docker is outside PATH,
   correct that account's environment and reopen the session. In a container, check
   the executor image and approved daemon endpoint separately.
3. Choose I and press Enter to cancel. Check that D is unchanged. Repeat I and
   approve only on the lab machine. Review APT's final transaction before accepting.
   If inactive use S. Starting Docker can restart workloads and alter networking.
4. Run T. A permission failure requires an access review. Docker group access is
   root-equivalent. Do not make the socket world writable. Check rootless options.
5. After interruption check systemctl status docker, dpkg --audit and local APT
   history privately. Wait for running installers. Resolve partial changes before
   acknowledging REVIEWED. Never retry automatically. Restore the VM snapshot
   after the lab. On shared machines review workloads before stopping a service
   or removing newly installed packages. Package removal may leave data behind.

See [Docker Linux guidance](https://docs.docker.com/engine/install/linux-postinstall/)
and [installation options](https://docs.docker.com/engine/install/).

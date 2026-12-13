#!/usr/bin/env bash
set -euo pipefail
echo "Local host $(hostname), account $(id -un)"
read -r -p 'Confirm local hostname: ' host
[[ $host == "$(hostname)" ]] || { echo 'Wrong host'; exit 1; }
VBoxManage list vms
read -r -p 'Enter the registered VM UUID without braces: ' uuid
[[ $uuid =~ ^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$ ]] || exit 2
unit="vbox-debian-$uuid.service"
echo "$unit"
VBoxManage showvminfo "$uuid" --machinereadable | grep -E '^(UUID|name|VMState|autostart-enabled)='
VBoxManage list runningvms
systemctl show "$unit" --no-pager -p LoadState -p ActiveState -p UnitFileState -p Result -p ExecMainStatus -p User
if [[ -c /dev/vboxdrv ]]; then echo 'Host VirtualBox device present'; else echo 'Host VirtualBox device missing'; fi
if [[ -r /sys/module/kvm/parameters/enable_virt_at_load ]]; then
    printf 'KVM enable_virt_at_load setting '
    cat /sys/module/kvm/parameters/enable_virt_at_load
fi
echo 'Confirm VMState, guest connectivity and application health separately from unit status.'

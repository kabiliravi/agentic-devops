"""Run from stdin over trusted SSH. No guest installation or persistent files."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import uuid


def verify_guest(expected, host, actual, name, hypervisor):
    machine = uuid.UUID(actual)
    if name.split(".")[0].lower() == host.split(".")[0].lower():
        raise ValueError("Physical host name detected")
    if hypervisor not in ("oracle", "kvm"):
        raise ValueError("Expected a virtual guest")
    if uuid.UUID(expected) not in (machine, uuid.UUID(bytes_le=machine.bytes)):
        raise ValueError("Guest hardware UUID mismatch")


def main(action, expected, host):
    if action not in ("probe", "shutdown") or os.geteuid() != 0:
        raise ValueError("Invalid action or missing guest privileges")
    name = socket.gethostname()
    actual = Path("/sys/class/dmi/id/product_uuid").read_text().strip()
    hypervisor = subprocess.check_output(["/usr/bin/systemd-detect-virt", "--vm"], text=True).strip()
    verify_guest(expected, host, actual, name, hypervisor)
    print("VERIFIED", expected, len(os.sched_getaffinity(0)), flush=True)
    if action == "shutdown":
        subprocess.run(["/usr/bin/systemctl", "--no-block", "poweroff"], check=True)


if __name__ == "__main__":
    main(*sys.argv[1:])

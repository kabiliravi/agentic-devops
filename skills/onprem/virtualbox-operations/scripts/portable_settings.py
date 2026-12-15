"""Offline edits for a single owner registration. No shell or host service changes."""
import getpass
import os
import socket

import portable_vm as vm
from backup_prompts import choose, confirm
from console_ui import ask, say


def settings(data):
    vm.need(data["VMState"] == "poweroff", "Shut down cleanly first. Never discard saved state.")
    return {key: data.get(key) for key in
            ("CfgFile", "cpus", "memory", "nic1", "macaddress1", "cableconnected1")}


def configure(uid, data):
    before = settings(data)
    say("Host", ascii(socket.gethostname()), "account", ascii(getpass.getuser()), "VM", uid)
    say("Adapter 1", ascii(before["nic1"]), "cable", ascii(before["cableconnected1"]))
    index = choose("Offline change", ["CPU count", "RAM in MiB", "Adapter 1 cable"])
    key = ("cpus", "memory", "cableconnected1")[index]
    old = before[key]
    if index == 2:
        vm.need(before["nic1"] not in (None, "none", "null") and old in ("on", "off"),
                "Requires an attached adapter with known cable state.")
        value = "off" if old == "on" else "on"
    else:
        vm.need(old and old.isdecimal(), "Missing original allocation.")
        import navigation as nav
        while True:
            value = ask("New allocation (whole number, B back or M main): ").strip()
            if value.lower() in ("b", "m"):
                raise nav.Jump(nav.PARENT if value.lower() == "b" else nav.MAIN)
            if value.isascii() and value.isdecimal() and len(value) <= 9 and int(value) > 0:
                if key != "cpus" or int(value) <= (os.cpu_count() or 0):
                    value = str(int(value))
                    break
            say("Enter a positive whole number within host CPU capacity.")
    if old == value:
        say("Already configured. No change.")
        return
    say(key, old, "->", value, "on", uid)
    say("Remains off. Check host capacity, licensing costs and console access. Boot or network may fail.")
    say("Record the old value for an approved offline reversal. Settings cannot restore data.")
    token = "APPLY " + uid
    vm.need(confirm("Confirm tested backup and change window. Type " + token + ": ", token), "Cancelled.")
    vm.need(settings(vm.info(uid)) == before, "Settings changed. Inspect again.")
    say("If interrupted, inspect before retrying. Original", key, old)
    vm.run("modifyvm", uid, "--" + key, value)
    vm.need(settings(vm.info(uid)) == dict(before, **{key: value}),
            "Verification failed. Leave off and inspect the original settings.")
    say("Verified", key, value, "VM remains off. Start separately and verify guest services.")

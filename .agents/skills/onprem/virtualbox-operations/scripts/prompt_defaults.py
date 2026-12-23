"""Private, host-scoped hints shared with local helpers. No credentials or approval tokens."""
from contextlib import contextmanager, nullcontext
from hashlib import sha256
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import tempfile

from console_ui import ask, say

ENV = "VBOX_MENU_SESSION"
FIELDS = {"owner", "vm", "address", "user", "hostname", "loopback", "endpoint", "remote", "path", "client", "cidr", "interface", "disk", "health_path"}


def persisted():
    return Path.home()/".local/state/skill-cli/virtualbox-operations/vbox-menu-defaults"


def forget():
    if os.environ.get(ENV) == str(persisted()):
        location("host", "owner")  # Validate the private directory before clearing hints.
        for file in persisted().iterdir():
            if re.fullmatch("[0-9a-f]{64}", file.name) and file.is_file() and not file.is_symlink():
                file.unlink()


@contextmanager
def session(persistent=False):
    previous = os.environ.get(ENV)
    if persistent:
        persisted().mkdir(mode=0o700, parents=True, exist_ok=True)
    with (nullcontext(persisted()) if persistent else tempfile.TemporaryDirectory(prefix="vbox-menu-")) as folder:
        os.environ[ENV] = str(folder)
        try:
            yield
        finally:
            if previous is None:
                os.environ.pop(ENV, None)
            else:
                os.environ[ENV] = previous


def location(scope, field):
    if field not in FIELDS:
        raise ValueError("Unsupported prompt hint")
    if not os.environ.get(ENV):
        return None
    folder = Path(os.environ[ENV])
    info = folder.lstat()
    if (not folder.is_absolute() or not stat.S_ISDIR(info.st_mode)
            or not folder.name.startswith("vbox-menu-")
            or (os.name != "nt" and (info.st_uid != os.geteuid() or info.st_mode & 0o077))):
        raise ValueError("Invalid launcher session directory")
    key = json.dumps([socket.gethostname(), scope, field]).encode()
    return folder / sha256(key).hexdigest()


def get(scope, field):
    file = location(scope, field)
    if file and file.is_file() and not file.is_symlink() and file.stat().st_size <= 1024:
        text = file.read_text(encoding="utf-8")
        if text.isprintable():
            return text
    return ""


def remember(scope, **values):
    for field, value in values.items():
        file = location(scope, field)
        if file and value and value.isprintable() and len(value) <= 512:
            with tempfile.NamedTemporaryFile(dir=file.parent, mode="w", encoding="utf-8", delete=False) as out:
                out.write(value)
            os.replace(out.name, file)


def prompt(label, default="", reader=ask):
    hint = f" [{default}]" if default and default.isprintable() else ""
    suffix = " (Enter accepts, - cancels)" if hint else ""
    value = reader(f"{label}{hint}{suffix}: ").strip()
    if value == "-":
        raise ValueError("Cancelled")
    return value or (default if hint else "")


def host_addresses():
    try:
        raw = subprocess.check_output(["ip", "-j", "-4", "addr", "show", "scope", "global"],
                                      stderr=subprocess.DEVNULL, timeout=3)
        return sorted({str(IPv4Address(a["local"])) for row in json.loads(raw)
                       for a in row["addr_info"] if a["family"] == "inet"})
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return []


def confirm_host():
    host = socket.gethostname()
    addresses = host_addresses()
    if addresses:
        say("Local host IPv4", ", ".join(addresses))
    value = prompt("Physical host", host)
    if value not in [host, *addresses]:
        raise ValueError("Different host. Use main menu 4 for a remote physical server.")


def owner(registry):
    import pwd
    suggested = get("host", "owner")
    if not suggested:
        try:
            paths = registry(pwd.getpwuid(os.geteuid())).values()
            owners = {p.stat().st_uid or p.parent.stat().st_uid for p in paths}
            if len(owners) == 1:
                suggested = pwd.getpwuid(owners.pop()).pw_name
        except (KeyError, OSError, ValueError):
            pass
    while True:
        value = prompt("VirtualBox owner", suggested)
        if not value:
            raise ValueError("Cancelled")
        try:
            return pwd.getpwnam(value)
        except KeyError:
            say("Unknown Linux login. Enter the owner's username.", kind="warn")


def vm_index(ids, account):
    ids = list(ids)
    previous = get("owner:" + account, "vm") or get("host", "vm")
    if previous in ids:
        return str(ids.index(previous) + 1)
    return "1" if len(ids) == 1 else ""


def selected(uid, account):
    remember("host", owner=account, vm=uid)
    remember("owner:" + account, vm=uid)


def ipv4(value):
    try:
        ip = IPv4Address(value)
        if not (ip.is_loopback or ip.is_multicast or ip.is_unspecified or ip.is_link_local):
            return str(ip)
    except ValueError:
        pass
    return ""


def discover(uid, data, slot=None):
    """Read Guest Additions and local neighbor cache. Never scan the subnet."""
    macs = {v.lower().replace(":", "") for k, v in data.items()
            if re.fullmatch(r"macaddress\d+", k) and (not slot or k == "macaddress" + slot)
            and data.get("nic" + k[10:]) != "none"}
    if not uid or not macs or not re.fullmatch(r"[a-fA-F0-9-]{36}", uid):
        return ""
    import lifecycle as ctl
    import pwd
    try:
        account = pwd.getpwuid(Path(data["CfgFile"]).stat().st_uid)
        command = (ctl.VBOX, "guestproperty", "enumerate", uid)
        if os.geteuid() != account.pw_uid:
            command = ctl.owner_command(account, *command)
        result = subprocess.run(command, capture_output=True, timeout=5, text=True)
        props = {}
        if result.returncode == 0:
            # Only accept one plausible non-root login as a suggestion.
            match = re.search(r"/VirtualBox/GuestInfo/OS/LoggedInUsersList\s*,\s*value:\s*"
                              r"([a-z_][a-z0-9_-]{0,31}),\s*timestamp:", result.stdout, re.I)
            if match and match[1] != "root" and not get(uid, "user"):
                remember(uid, user=match[1])
                say("Suggested login from Guest Additions. Verify the SSH account.")
            for index, name, value in re.findall(
                    r"/VirtualBox/GuestInfo/Net/(\d+)/(MAC|V4/IP)\s*,\s*value:\s*([^,\s]+)", result.stdout, re.I):
                props.setdefault(index, {})[name.lower()] = value
        found = {ipv4(v.get("v4/ip", "")) for v in props.values()
                 if v.get("mac", "").lower().replace(":", "") in macs} - {""}
        if len(found) == 1:
            return found.pop()
    except (KeyError, OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        rows = json.loads(subprocess.check_output(["ip", "-j", "-4", "neigh", "show"],
                                                  stderr=subprocess.DEVNULL, timeout=3))
        found = {ipv4(row["dst"]) for row in rows
                 if row.get("lladdr", "").replace(":", "").lower() in macs
                 and not {"FAILED", "INCOMPLETE"} & set(row.get("state", []))} - {""}
        return found.pop() if len(found) == 1 else ""
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return ""


def guest_hints(uid, data, slot=None):
    import pwd
    if slot and sum(k.startswith("macaddress") for k in data) > 1:
        address = get((uid, slot), "address") or discover(uid, data, slot)
    else:
        address = get(uid, "address") or discover(uid, data, slot)
    username = get(uid, "user")
    if not username:
        try:
            owner = Path(data["CfgFile"]).stat().st_uid
            if owner:
                username = pwd.getpwuid(owner).pw_name
                say("Suggested guest login from settings owner. Verify the guest account.")
        except (OSError, KeyError):
            pass
    name = get(uid, "hostname") or data.get("name", "").split(".")[0]
    return username, address, name


def destination(uid, data, numeric=False):
    previous = get(uid, "endpoint")
    if previous and (not numeric or ("@" in previous and ipv4(previous.split("@")[-1]))):
        return previous
    user, address, _ = guest_hints(uid, data)
    if user and address:
        return user + "@" + address
    if address:
        login = prompt("Guest SSH login for " + address + " or complete user@host")
        if login and "@" not in login:
            return login + "@" + address
        return login
    if user:
        value = prompt("Guest IPv4 for " + user + " or complete SSH destination")
        return user + "@" + value if ipv4(value) else value
    return ""


def connected(uid, endpoint):
    remember(uid, endpoint=endpoint)
    if "@" in endpoint:
        login, address = endpoint.split("@")
        remember(uid, user=login, address=ipv4(address))

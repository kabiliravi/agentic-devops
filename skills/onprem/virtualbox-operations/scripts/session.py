"""Build the selected shell workflow for this invocation in a private directory."""
import hashlib
import ipaddress

from pathlib import Path
import re
import subprocess
import tempfile
import uuid
import prompt_defaults as hints
from console_ui import say as print, ask as input

TEMPLATES = Path(__file__).resolve().parents[1] / "assets/templates"


def safe(value, pattern=r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*"):
    if not re.fullmatch(pattern, value) or ".." in value:
        raise ValueError("Empty or unsupported identifier or path")
    return value


def colon(mac):
    return ":".join(mac[i:i+2] for i in range(0, 12, 2)).lower()


def profile(uid, d, nat):
    uid = str(uuid.UUID(uid))
    if d.get("nic1") != "bridged":
        raise ValueError("The additional shell tools require a bridged first NIC")
    mac = safe(d["macaddress1"].upper(), "[A-F0-9]{12}")
    test = "02" + hashlib.sha256(uid.encode()).hexdigest()[:10].upper()
    print("Selected", d["name"], uid, "primary bridge", d["bridgeadapter1"], colon(mac))
    login, ip, hostname = hints.guest_hints(uid, d, "1")
    user = safe(hints.prompt("Guest SSH username", login))
    name = safe(hints.prompt("Guest short hostname", hostname), "[a-zA-Z0-9][a-zA-Z0-9-]*")
    if ip:
        print("Suggested guest IPv4", ip, "Confirm the network prefix.")
    prior = hints.get(uid, "cidr")
    address = hints.prompt("Guest IPv4 with prefix length", prior if prior.startswith(ip + "/") else "")
    if "/" not in address:
        raise ValueError("Include the network prefix length")
    guest = ipaddress.IPv4Interface(address)
    nic = safe(hints.prompt("Guest interface name for the primary MAC", hints.get(uid, "interface")))
    loop = ipaddress.IPv4Address(hints.prompt("Loopback IPv4 for local comparisons", hints.get(uid, "loopback") or "127.0.0.1"))
    if not loop.is_loopback or guest.ip.is_loopback or guest.ip.is_multicast or guest.ip.is_unspecified:
        raise ValueError("Check loopback and guest addresses")
    cfg = Path(d["CfgFile"])
    disks = [v for v in d.values() if isinstance(v, str) and v.startswith("/") and v.lower().endswith(".vdi")]
    disk = hints.prompt("Absolute guest disk path for storage checks",
                        hints.get(uid, "disk") or (disks[0] if len(disks) == 1 else ""))
    if not Path(disk).is_file():
        raise ValueError("Guest disk not found")
    log = Path(d.get("LogFldr") or cfg.parent/"Logs")/"VBox.log"
    paths = [safe(str(path), r"/[a-zA-Z0-9_./ +:-]+") for path in (cfg, disk, log)]
    gateway = network = temp = ""
    if nat:
        gateway = str(ipaddress.IPv4Address(input("Existing guest default gateway: ").strip()))
        addr = ipaddress.IPv4Interface(input("Unused private test NIC address with /24 prefix: ").strip())
        if (addr.network.prefixlen != 24 or not addr.ip.is_private or addr.ip.is_loopback
                or addr.ip.is_link_local or addr.ip.is_reserved or addr.ip.is_multicast
                or addr.network.overlaps(guest.network) or not 5 <= int(addr.ip) % 256 <= 254):
            raise ValueError("Use an unused private /24 with a host number from 5 to 254")
        network, temp = str(addr.network), str(addr.ip)
    hints.remember(uid, user=user, hostname=name, address=str(guest.ip), cidr=str(guest),
                   interface=nic, loopback=str(loop), disk=disk, endpoint=user+"@"+str(guest.ip))
    return dict(USER=user, HOST=name, IP=str(guest.ip), TARGET=user+"@"+str(guest.ip),
                PREFIX=str(guest.network.prefixlen), NIC=nic, LOOP=str(loop), VM=safe(d["name"],r"[a-zA-Z0-9_][a-zA-Z0-9_ .-]*"),
                UUID=uid, MAC=mac, COLON=colon(mac), TESTMAC=test, TESTCOLON=colon(test),
                BRIDGE=safe(d["bridgeadapter1"]), CFG=paths[0], DISK=paths[1], LOG=paths[2],
                GW=gateway, NET=network, NETRE=re.escape(network), NAT=temp)


def render(values, root):
    for src in TEMPLATES.rglob("*.in"):
        dst = root / src.relative_to(TEMPLATES).with_suffix("")
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = re.sub(r"@@([A-Z]+)@@", lambda match: values[match[1]], src.read_text())
        if "@@" in text:
            raise ValueError("Unresolved template marker in "+src.name)
        dst.write_text(text)
        dst.chmod(0o700)
        subprocess.run(["bash", "-n", str(dst)], check=True)


def guided(uid, d, folder):
    actions = {
        "1": ("Guided diagnostics", "fixing-vm-net/001-guided.sh"),
        "2": ("Paired disk and HTTPS sample", "003-host-run-paired-test.sh"),
        "3": ("Compare guest CPU with dashboard open and closed", "perform-fix/002-live-comparison.sh"),
        "4": ("Webmin service checks, controlled restart and weight rollback", "perform-fix/001-perform-fix.sh"),
        "5": ("Optional NAT trial or removal", "fixing-vm-net/001-guided.sh"),
        "6": ("Baseline host checks", "001-host-baseline.sh"),
        "7": ("Download completed diagnostic log", "006-host-retrieve.sh"),
        "8": ("Optional SSH key enrollment, changes guest authorized keys", "002-host-optional-ssh-key.sh"),
        "9": ("Copy diagnostic helpers to the guest home directory", "manual-004/001-host-copy.sh"),
        "10": ("Open guest shell for previously copied helpers", "manual-004/002-host-connect.sh"),
        "11": ("Fetch manual guest report", "manual-004/005-host-fetch.sh"),
        "12": ("Run combined bridge-only diagnostics", "fixing-vm-net/01-diagnostics/001-run-remaining.sh"),
    }
    icons = "🔎 📊 📈 🧰 🌐 🖥️ 📥 🔑 📤 💻 📄 🔗".split()
    for key, (label, _) in actions.items():
        print(key, label, icon=icons[int(key) - 1])
    choice = input("Workflow number, Enter cancels: ").strip()
    if choice not in actions:
        return
    if choice == "5" and (folder/"pending.json").exists():
        raise ValueError("Resolve pending trial first")
    values = profile(uid, d, choice == "5")
    print("Local VM", uid, "Guest", values["HOST"], values["TARGET"], "Action", actions[choice][0])
    if choice == "5":
        print("Temporary NAT subnet", values["NET"], "Guest test address", values["NAT"])
    if input("Type RUN to continue: ") != "RUN":
        return
    with tempfile.TemporaryDirectory(prefix="vbox-tools-") as tmp:
        root = Path(tmp)
        render(values, root)
        for subdir in ("", "fixing-vm-net", "perform-fix"):
            output = folder / "reports" / subdir
            output.mkdir(parents=True, exist_ok=True)
            (root/subdir/"results").symlink_to(output.resolve())
        print("Reports under", folder/"reports", flush=True)
        subprocess.run(["bash", str(root/actions[choice][1])], cwd=root, check=True)

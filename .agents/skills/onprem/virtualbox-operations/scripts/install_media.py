"""Read HTTPS release indexes only for the selected guest. Never execute page content."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen

import navigation as nav
from backup_prompts import choose, confirm
from console_ui import ask, say, activity, download_progress

# Root, version directory pattern, subdirectory, compatible filenames in preference order.
# {a} = Debian architecture, {r} = RPM architecture.
INDEX = {
    "Debian": ("cdimage.debian.org/debian-cd/", r"\d+\.\d+\.\d+", "{a}/iso-cd/",
               [r"debian-[\d.]+-{a}-netinst.iso"]),
    "Ubuntu": ("releases.ubuntu.com/", r"\d\d\.(?:04|10)", "",
               [r"ubuntu-[\d.]+-live-server-{a}.iso", r"ubuntu-[\d.]+-desktop-{a}.iso"]),
    "Linux Mint": ("mirrors.edge.kernel.org/linuxmint/stable/", r"\d+(?:\.\d+)?", "",
                   [r"linuxmint-[\d.]+-xfce-64bit.iso", r"linuxmint-[\d.]+-(?:mate|cinnamon)-64bit.iso"]),
    "Kali": ("cdimage.kali.org/", r"kali-\d{4}\.\d+", "",
             [r"kali-linux-[\d.]+-installer-netinst-{a}.iso", r"kali-linux-[\d.]+-installer-{a}.iso"]),
    "Raspberry Pi OS": ("downloads.raspberrypi.com/rpd_x86/images/", r"rpd_x86-[\d-]+", "",
                        [r"[\d-]+-raspios-\w+-amd64.iso"]),
    "Fedora": ("dl.fedoraproject.org/pub/fedora/linux/releases/", r"\d+", "Server/{r}/iso/",
               [r"Fedora-Server-netinst-{r}-[\d.]+-[\d.]+.iso"]),
    "CentOS": ("mirror.stream.centos.org/", r"\d+-stream", "BaseOS/{r}/iso/",
               [r"CentOS-Stream-\d+-[\d.]+-{r}-boot.iso"]),
    "Rocky": ("download.rockylinux.org/pub/rocky/", r"\d+", "isos/{r}/",
              [r"Rocky-[\d.]+-{r}-boot.iso", r"Rocky-[\d.]+-{r}-minimal.iso"]),
    "AlmaLinux": ("repo.almalinux.org/almalinux/", r"\d+", "isos/{r}/",
                  [r"AlmaLinux-[\d.]+-{r}-boot.iso", r"AlmaLinux-[\d.]+-{r}-minimal.iso"]),
    "Arch": ("geo.mirror.pkgbuild.com/iso/", r"\d{4}\.\d\d\.\d\d", "",
             [r"archlinux-[\d.]+-x86_64.iso"]),
    "FreeBSD": ("download.freebsd.org/releases/ISO-IMAGES/", r"\d+\.\d+", "",
                [r"FreeBSD-[\d.]+-RELEASE-{bsd}-bootonly.iso", r"FreeBSD-[\d.]+-RELEASE-{bsd}-disc1.iso"]),
    "NetBSD": ("cdn.netbsd.org/pub/NetBSD/iso/", r"\d+\.\d+(?:\.\d+)?", "",
               [r"NetBSD-[\d.]+-{a}.iso"]),
    "OpenBSD": ("cdn.openbsd.org/pub/OpenBSD/", r"\d+\.\d+", "{a}/",
                [r"cd\d+.iso", r"install\d+.iso"]),
    "MX Linux": ("mirror.math.princeton.edu/pub/mxlinux-iso/MX/Final/Xfce/",
                 r"MX-[\d.]+_Xfce(?:_ahs)?_x64\.iso", "", []),
    "openSUSE": ("download.opensuse.org/distribution/leap/", r"1[6-9]\.\d+", "installer/iso/",
                 [r"agama-installer\.{r}-Leap_[\d.]+.iso"]),
    "DragonFly": ("avalon.dragonflybsd.org/iso-images/", r"dfly-x86_64-[\d.]+_REL\.iso", "", []),
}
PAGES = {
    "Pop!_OS": "https://system76.com/download-pop/",

    "Red Hat": "https://developers.redhat.com/products/rhel/download",
    "Oracle Linux": "https://yum.oracle.com/oracle-linux-isos.html",

    "Windows 10": "https://www.microsoft.com/software-download/windows10ISO",
    "Windows 11": "https://www.microsoft.com/software-download/windows11",
    "Windows Server": "https://www.microsoft.com/en-us/evalcenter/windows-server",
    **{k: "https://www.microsoft.com/software-download/" for k in ("Windows 7", "Windows 8", "Windows 8.1")},
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def open_https(url):
    require(urlsplit(url).scheme == "https", "HTTPS required.")
    response = urlopen(url, timeout=30)
    if urlsplit(response.geturl()).scheme != "https":
        response.close()
        raise ValueError("Non-HTTPS redirect.")
    return response


def page(url):
    with activity("Reading release information"), open_https(url) as stream:
        body = stream.read(2_000_001)
        require(len(body) <= 2_000_000, "Unexpectedly large index.")
        return body.decode("utf-8", "replace")


def links(html):
    if html.lstrip().startswith("{"):
        data = json.loads(html)
        return {entry["name"] for entry in data["data"] if re.fullmatch(r"[a-zA-Z0-9_+.-]+/?", entry["name"])}
    return set(re.findall(r'''href=["'](?:\./)?([a-zA-Z0-9_+.-]+/?)["']''', html, re.I))


def numbers(name):
    return tuple(map(int, re.findall(r"\d+", name.replace("amd64", "").replace("arm64", ""))))


def versions(osname, html):
    pattern = INDEX[osname][1]
    options = {s.rstrip("/") for s in links(html) if re.fullmatch(pattern, s.rstrip("/"))}
    if osname == "Ubuntu":
        def priority(v):
            return (v.endswith(".04") and int(v[:2]) % 2 == 0, numbers(v))
    else:
        priority = numbers
    return sorted(options, key=priority, reverse=True)


def select(label, values):
    require(values, "No compatible release found. Use publisher media.")
    return values[choose(label, values, default="1")]


def checksum(text, filename):
    name = re.escape(filename)
    for line in text.splitlines():
        for length in (256, 512):
            digest = r"([0-9a-fA-F]{%d})" % (length // 4)
            for pattern in (digest + r"\s+\*?(?:\./)?" + name,
                            rf"SHA{length}\s*\({name}\)\s*=\s*" + digest):
                match = re.fullmatch(pattern, line.strip())
                if match:
                    return match[1].lower()
    return ""


def discover(osname, arm):
    if osname not in INDEX:
        url = PAGES.get(osname)
        if not url:
            say("Use the selected distribution's official ISO and published SHA-256.")
            return None
        say("Publisher", url)
        html = page(url)
        if osname == "Oracle Linux":
            arch = "aarch64" if arm else "x86_64"
            urls = set(re.findall(r'https://yum\.oracle\.com/ISOS/OracleLinux/OL\d+/u\d+/'
                                  + arch + r'/OracleLinux-R\d+-U\d+-' + arch + r'-boot\.iso', html))
            url = select("Boot ISO", sorted(urls, key=numbers, reverse=True))
            return url, ""
        pattern = {"Red Hat": r"(?:RHEL|Red Hat Enterprise Linux)\s+\d+\.\d+",
                   "Pop!_OS": r"\d{2}\.04 LTS",
                   "Windows Server": r"Windows Server 20\d\d"
                   }.get(osname, r"\b\d\dH[12]\b")
        releases = sorted(set(re.findall(pattern, re.sub("<[^>]*>", " ", html))), key=numbers, reverse=True)
        if releases and osname not in ("Windows 7", "Windows 8", "Windows 8.1"):
            say("Check availability and license on publisher page. Page mentions", ", ".join(releases[:12]))
        say("Use publisher-approved local media. No verified public ISO feed configured.")
        return None
    root, _, suffix, patterns = INDEX[osname]
    root = "https://" + root
    say("Release index", root)
    require(not arm or osname not in ("Linux Mint", "Raspberry Pi OS", "Arch", "DragonFly", "MX Linux"),
            "This index offers PC media only.")
    arch = dict(a="arm64" if arm else "amd64", r="aarch64" if arm else "x86_64",
                bsd="arm64-aarch64" if arm else "amd64")
    query = "?jsontable" if osname == "openSUSE" else ""
    choices = versions(osname, page(root + query))
    if osname == "openSUSE":
        published = page("https://get.opensuse.org/leap/")
        current = re.search(r"/leap/(1[6-9]\.\d+)/", published)
        if current:
            choices = [v for v in choices if numbers(v) <= numbers(current[1])]
    archive = "https://cdimage.debian.org/mirror/cdimage/archive/"
    if osname == "Debian" and choices:
        try:
            older = versions(osname, page(archive))
            choices += [v + " (archive)" for v in older if v not in choices and numbers(v)[0] >= 11]
        except (OSError, ValueError):
            say("Archive unavailable. Showing current releases.")
    say("Newest listed release first (Ubuntu LTS first). Older versions may be unsupported.")
    if osname == "Debian" and len(choices) > 8:
        first = choices[:7] + ["Browse older archived point releases"]
        version = select("Release", first)
        if version == first[-1]:
            version = select("Archived release", choices[7:])
    else:
        version = select("Release", choices)
    if osname == "MX Linux":
        return root + version, checksum(page(root + version + ".sha256"), version)
    if osname == "DragonFly":
        return root + version, ""
    if version.endswith(" (archive)"):
        root, version = archive, version.split()[0]
    if arm and osname == "Ubuntu":
        root, suffix = "https://cdimage.ubuntu.com/releases/", "release/"
    base = root + version + "/" + suffix.format(**arch)
    files = links(page(base + query))
    images = []
    for pattern in patterns:
        images.extend(sorted((f for f in files if re.fullmatch(pattern.format(**arch), f)
                              and f.endswith(".iso")), key=numbers, reverse=True))
    image = select("Installer ISO", images)
    manifests = [image + ".CHECKSUM", image + ".sha256", "SHA256SUMS", "SHA256SUM",
                 "SHA256", "CHECKSUM", "sha256sum.txt", "sha256sums.txt", "SHA512SUMS", "SHA512"]
    manifests.extend(sorted(f for f in files if f.endswith("-CHECKSUM") or f.startswith("CHECKSUM.SHA256-")
                            and "-RELEASE-" in f and f.endswith(arch["bsd"])))
    for name in manifests:
        if name in files:
            digest = checksum(page(base + name), image)
            if digest:
                say("Checksum source", base + name)
                return base + image, digest
    return base + image, ""


def download(url, digest, job=None):
    say("ISO", url)
    if not digest:
        while True:
            digest = ask("Publisher SHA-256 (B back, M main): ").strip().lower()
            if digest in ("b", "m"):
                raise nav.Jump(nav.PARENT if digest == "b" else nav.MAIN)
            if re.fullmatch(r"[a-f0-9]{64}", digest):
                break
            say("Enter exactly 64 hexadecimal digits.")
    require(re.fullmatch(r"[a-f0-9]{64}|[a-f0-9]{128}", digest), "Invalid checksum.")
    default = Path.home() / "Downloads"
    if job:
        default = Path(job.row["draft"].get("directory", default))
    while True:
        reply = ask(f"ISO download folder [{default}] (B back, M main): ").strip().strip('"')
        if reply.lower() in ("b", "m"):
            raise nav.Jump(nav.PARENT if reply.lower() == "b" else nav.MAIN)
        directory = Path(reply or default).expanduser()
        if directory.is_absolute() and (directory.is_dir() or
                (directory.parent.is_dir() and not os.path.lexists(directory))):
            break
        say("Choose an absolute folder under an existing directory.")
    filename = urlsplit(url).path.split("/")[-1]
    require(re.fullmatch(r"[A-Za-z0-9_.+-]+\.iso", filename), "Unsafe ISO filename.")
    target = directory.resolve() / filename
    if job:
        job.update("ISO destination", directory=directory)
    if os.path.lexists(target):
        require(target.is_file() and not target.is_symlink(), "Unsafe existing file.")
        say("Checking existing file without overwriting", target)
        with target.open("rb") as source:
            transfer(source, digest)
        return target
    say("Destination (creates folder if missing)", target, "May use several GiB of disk and network bandwidth.")
    require(confirm("Type DOWNLOAD to save and verify this ISO: ", "DOWNLOAD"), "Cancelled.")
    directory.mkdir(mode=0o700, exist_ok=True)
    with open_https(url) as source:
        size = int(source.headers.get("Content-Length", 0))
        limit = min(shutil.disk_usage(directory).free - 128 * 2**20, 16 * 2**30)
        require(0 <= size <= limit, "Insufficient disk space or oversized ISO.")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
            temp = Path(output.name)
            try:
                transfer(source, digest, output, limit, size)
                output.close()
                os.link(temp, target)  # Atomic, refuses to replace a concurrent download.
            finally:
                output.close()
                temp.unlink()
    say("Verified", target)
    return target


def transfer(source, digest, output=None, limit=None, size=0):
    sha = hashlib.sha256() if len(digest) == 64 else hashlib.sha512()
    total = 0
    if output is not None:
        update = download_progress(size)
        update(0)
    for chunk in iter(lambda: source.read(2**20), b""):
        total += len(chunk)
        if output is not None:
            require(total <= limit, "Download exceeded disk budget.")
            output.write(chunk)
            if not size or total < size:
                update(total)
        sha.update(chunk)
    if output is not None:
        require(not size or size == total, "Download size mismatch. Retry the ISO download.")
        update(total, final=True)
    require(total and sha.hexdigest() == digest, "Checksum mismatch. Do not use this ISO.")

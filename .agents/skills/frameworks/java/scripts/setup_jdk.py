"""Local JDK inventory and explicitly approved package installation."""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def homes():
    win = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    roots = [Path("/usr/lib/jvm"), Path("/Library/Java/JavaVirtualMachines"),
             Path.home() / ".sdkman/candidates/java", Path.home() / ".jdks"]
    if sys.platform == "win32":
        roots = [win / vendor for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Amazon Corretto")]
    candidates = []
    if os.getenv("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]))
    for tool in ("java", "javac"):
        found = shutil.which(tool)
        if found:
            candidates.append(Path(found).resolve().parent.parent)
    for root in roots:
        if root.is_dir():
            candidates.extend(root.glob("*/Contents/Home" if sys.platform == "darwin" else "*"))
    suffix = ".exe" if sys.platform == "win32" else ""
    for home in dict.fromkeys(p.resolve() for p in candidates):
        if not (home / "bin" / ("java" + suffix)).is_file():
            continue
        version = "unknown"
        release = home / "release"
        if release.is_file():
            with release.open("rb") as stream:
                for line in stream.read(32768).decode("utf8", "replace").splitlines():
                    if line.startswith('JAVA_VERSION="'):
                        value = line.split('"')[1]
                        if all(c in "0123456789._+-" for c in value):
                            version = value
        yield home, version, (home / "bin" / ("javac" + suffix)).is_file()


def inventory():
    print("Python", platform.python_version(), "Architecture", platform.machine())
    for tool in ("java", "javac", "jar", "jshell", "mvn", "gradle", "git",
                 "winget", "brew", "apt-get", "dnf", "sudo"):
        print(tool, shutil.which(tool) or "missing on PATH")
    installed = list(homes())
    for home, version, compiler in installed:
        print("JDK" if compiler else "Runtime", version, home)
    if not installed:
        print("No runtime detected in common locations.")
    return installed


def command(major, system):
    if major not in ("17", "21", "25"):
        raise ValueError("Choose 17, 21 or 25.")
    if system == "Windows":
        return ["winget", "install", "--id", f"EclipseAdoptium.Temurin.{major}.JDK",
                "--exact", "--source", "winget"]
    if system == "Darwin":
        return ["brew", "install", "--cask", "temurin@" + major]
    if system == "Linux":
        if shutil.which("apt-get"):
            return ["apt-get", "install", f"openjdk-{major}-jdk"]
        if shutil.which("dnf"):
            return ["dnf", "install", f"java-{major}-openjdk-devel"]
    raise ValueError("Unsupported package manager. Install a vendor JDK manually, then check again.")


def install(ui, verify):
    before = inventory()
    major = ui.ask("JDK major required by project (17, 21 or 25)", field="jdk_major")
    args = command(major, platform.system())
    if any(full and version.split(".")[0] == major for _, version, full in before):
        print("JDK already detected. Select its JAVA_HOME and bin on PATH, then use T.")
        return
    if not shutil.which(args[0]):
        raise ValueError("Missing " + args[0] + ". Set up the package manager or install manually.")
    if platform.system() == "Linux" and os.geteuid() != 0:
        if not shutil.which("sudo"):
            raise ValueError("Ask your administrator to install the selected JDK.")
        args.insert(0, "sudo")
    print("Local host", platform.node(), "Command:", *args)
    print("Downloads packages, uses disk and may change system Java defaults or require admin.")
    print("Record current JAVA_HOME and PATH. Restore defaults before removing a new package.")
    print("Check package availability and network costs. Use only on a development host.")
    if not sys.stdin.isatty() or ui.ask("Type INSTALL to proceed",suggest="INSTALL") != "INSTALL":
        print("Cancelled. No package command issued.")
        return
    ui.remember("pending", major)
    ui.event("install_started")
    subprocess.run(args, check=True, timeout=1200)
    if not any(full and version.split(".")[0] == major for _, version, full in inventory()):
        raise ValueError("Package finished but JDK not detected. Reopen the terminal and inspect before retrying.")
    ui.remember("pending", "")
    ui.event("jdk_detected")
    print("Selected JDK detected. Testing active PATH separately.")
    verify(True, major)

"""Interactive Docker setup for one local development host."""
import os
import platform
import shutil
import sys
from pathlib import Path

from preflight import discover, distro, run, service, verify
from runtime import UI, Jump


def plan(action, cli):
    if platform.system() == "Windows":
        if action != "I" or cli:
            print("Windows supports CLI installation only. Check the Windows container service separately.")
            return
        if not shutil.which("winget"):
            print("WinGet unavailable. Use an authorized Windows console with App Installer.")
            return
        package = ["--id", "Docker.DockerCLI", "--exact", "--source", "winget"]
        code, _ = run("winget", "show", *package, "--disable-interactivity")
        if code:
            print("WinGet cannot verify Docker.DockerCLI. Review package source access.")
            return
        print("Windows machine scope requires an administrator. Docker Engine is separate.")
        return ["winget", "install", *package, "--scope", "machine"]
    if (distro() not in ("ubuntu", "debian") or not Path("/run/systemd/system").is_dir()
            or any(Path(p).exists() for p in ("/.dockerenv", "/run/.containerenv"))
            or os.getenv("DOCKER_HOST") or os.getenv("DOCKER_CONTEXT")):
        print("Manual setup required. Use a Debian/Ubuntu systemd host without endpoint overrides.")
        return
    state = service()
    if action == "S":
        if cli and cli != "outside" and state == "inactive":
            return ["systemctl", "start", "docker.service"]
        print("Start requires an installed CLI and inactive Docker service. Inspect failed units first.")
        return
    if cli or state != "missing" or shutil.which("dockerd") or Path("/var/run/docker.sock").exists():
        print("Existing or uncertain installation. Repair PATH or inspect service before installing.")
        return
    packages = ["docker.io"]
    code, policy = run("apt-cache", "policy", "docker-cli")
    if not code and any(line.strip().startswith("Candidate: ") and "(none)" not in line
                        for line in policy.splitlines()):
        packages.append("docker-cli")
    code, out = run("apt-get", "--simulate", "--no-remove", "install", *packages)
    if code or "Remv " in out or not any(
            line.startswith("0 upgraded,") for line in out.splitlines()):
        print("No safe installation plan. Review APT sources, conflicts, upgrades and package indexes.")
        return
    for line in out.splitlines():
        if line.startswith("Inst "):
            print(" ".join(line.split()[:3]))
    print("Review configured package origins and versions with apt-cache policy", *packages)
    return ["apt-get", "--no-remove", "install", *packages]


def change(ui, action, cli):
    ui.event("install_review" if action == "I" else "start_review")
    cmd = plan(action, cli)
    if not cmd:
        return
    if cmd[0] != "winget" and os.geteuid():
        cmd = ["sudo", *cmd]
    print("Target", platform.node(), " ".join(cmd))
    if cmd[0] == "winget":
        print("Downloads the CLI, uses disk and may change machine PATH. Reconnect after installation.")
    else:
        print("Host-wide. May download packages, use disk/network, change firewall rules and start containers.")
    print("Confirm a restorable host backup. Stopping Docker or removing packages may leave data and rules.")
    if not sys.stdin.isatty() or ui.ask("Type APPLY to proceed, Enter cancels") != "APPLY":
        ui.event("cancelled")
        print("Cancelled")
        return
    ui.remember("pending", action)
    ui.event("pending")
    code, _ = run(*cmd, write=True)
    found = discover()
    ok = verify(found, client_only=True) if cmd[0] == "winget" else verify(found)
    if code or not ok:
        ui.event("unverified")
        print("Change unverified. Inspect package and service status before another attempt.")
        return
    ui.remember("pending", "")
    ui.event("verified")


def main():
    ui = UI("docker-setup")
    while True:
        try:
            if ui.data.get("pending"):
                print("Previous change unresolved. Review local status and package history first.")
                verify(discover())
                if ui.ask("Type REVIEWED after reconciliation or Enter to exit") != "REVIEWED":
                    return
                ui.remember("pending", "")
            actions = [("D", "🔍", "Discover Docker and prerequisites"),
                       ("T", "🧪", "Test CLI and local Engine"),
                       ("I", "📦", "Review or install Docker (Windows CLI only)"),
                       ("S", "▶", "Review or start inactive Linux Engine"),
                       ("P", "📋", "Read recovery plan")]
            if ui.data.get("action") in ("D", "T"):
                actions.append(("R", "🔄", "Repeat " + ui.data["action"]))
            actions.append(("F", "🧹", "Forget diagnostic"))
            action = ui.menu("Docker setup on " + platform.node(), actions, root=True)
            if action == "F":
                ui.remember("action", "")
            elif action == "P":
                print((Path(__file__).resolve().parents[1] / "references/plan.md").read_text("utf8"))
            elif action in ("I", "S"):
                change(ui, action, discover())
            else:
                if action == "R":
                    action = ui.data["action"]
                ui.remember("action", action)
                cli = discover()
                if action == "T":
                    ui.event("verified" if verify(cli) else "unverified")
                else:
                    ui.event("cli_missing" if not cli else "outside_path" if cli == "outside" else "cli_found")
        except Jump:
            continue


if __name__ == "__main__":
    try:
        from target import select_target
        select_target(__file__, main)
    except (KeyboardInterrupt, EOFError):
        print("Stopped. Review any pending changes before retrying.")

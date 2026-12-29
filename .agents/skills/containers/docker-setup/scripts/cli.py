"""Interactive Docker setup for one local development host."""
import os
import platform
import shutil
import sys
from pathlib import Path

from preflight import daemon_path, discover, distro, run, service, verify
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
    if cli or state != "missing" or daemon_path() or Path("/var/run/docker.sock").exists():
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
    if cmd[0] == "winget":
        ok = verify(found, client_only=True)
    else:
        ok = verify(found)
        if not code and not ok and service() == "active" and verify(found, client_only=True):
            print("Docker CLI installed and service active. Login access remains unverified.")
            ok = True
    if code or not ok:
        ui.event("unverified")
        print("Change unverified. Inspect package and service status before another attempt.")
        return
    ui.remember("pending", "")
    ui.event("change_verified")
    if cmd[0] != "winget":
        from access import guide
        if ui.ask("A checks login and Jenkins access now, Enter returns").upper() == "A":
            ui.remember("action", "A")
            guide(ui)


def main():
    ui = UI("docker-setup")
    from host_trust import handoff
    suggestions = handoff()
    while True:
        try:
            if ui.data.get("pending"):
                print("Previous change unresolved. Review status before continuing.")
                print({"group": "Check account membership.", "restart": "Check Jenkins PID and groups.",
                       "smoke": "Check for an interrupted hello-world run."}.get(
                           ui.data.get("pending"), "Check package and service status."))
                verify(discover())
                if platform.system() == "Linux":
                    from access import report
                    report()
                    if ui.data["pending"] in ("I", "S"):
                        code, issues = run("dpkg", "--audit")
                        print("Package audit:", "needs review" if code or issues.strip() else "clean")
                if ui.ask("Type REVIEWED after reconciliation or Enter to exit") != "REVIEWED":
                    return
                ui.remember("pending", "")
            if suggestions is not None:
                hints, suggestions = suggestions, None
                if platform.system() != "Linux":
                    print("SSH trust repair needs the Linux Docker daemon host. Return and select S or K.")
                    return
                from host_trust import guide
                ui.begin_run("K")
                guide(ui, hints)
                ui.ask("Enter to return to Jenkins. Verify the smoke result before rebuilding")
                return
            actions = [("D", "🔍", "Discover Docker and prerequisites"),
                       ("T", "🧪", "Test CLI and local Engine"),
                       ("I", "📦", "Review or install Docker on Linux or CLI on Windows"),
                       ("S", "▶", "Review or start inactive Linux Engine"),
                       ("P", "📋", "Read recovery plan")]
            if platform.system() == "Linux":
                actions.insert(2, ("K", ">", "Jenkins Docker bind | verify, provision and smoke-test SSH trust"))
                actions.insert(2, ("A", ">", "Troubleshoot login and Jenkins access, repair and run hello-world"))
            action = ui.workflow("Docker setup on " + platform.node(), actions)
            if action == "K":
                from host_trust import guide
                guide(ui)
            elif action == "A":
                from access import guide
                guide(ui)
            elif action == "P":
                print((Path(__file__).resolve().parents[1] / "references/plan.md").read_text("utf8"))
            elif action in ("I", "S"):
                change(ui, action, discover())
            else:
                cli = discover()
                if action == "T":
                    ok = verify(cli)
                    ui.event("verified" if ok else "unverified")
                    if not ok and platform.system() == "Linux" and service() == "active" and cli:
                        print("Choose A to troubleshoot both accounts without reinstalling.")
                else:
                    ui.event("cli_missing" if not cli else "outside_path" if cli == "outside" else "cli_found")
        except (OSError, KeyError) as error:
            print("Host check failed.", type(error).__name__, "Review privileges and retry.")
        except Jump:
            continue


if __name__ == "__main__":
    try:
        from target import select_target
        select_target(__file__, main)
    except (KeyboardInterrupt, EOFError):
        print("Stopped. Review any pending changes before retrying.")

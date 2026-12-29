"""Role-aware VirtualBox terminal launcher. No state file can authorize a change."""
import argparse
from contextlib import nullcontext
import json
import os
import platform
import socket
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import application_health as health
import backup_prompts as prompt
import diagnosis
import job_history
import repository
import setup_tools
import portable_vm as vm
from checkpoint import State
import navigation as nav
import prompt_defaults as hints
from console_ui import say as print, ask as input, activity, section as heading

HERE = Path(__file__).resolve().parent
ROLES = {"host": "Physical host / VirtualBox owner", "guest": "Inside the guest VM",
         "client": "Trusted client / workstation"}
DEBIAN = {
    "audit": ("Debian post-boot and KVM audit", "004-post-boot.sh"),
    "legacy": ("Debian owner-aware CPU, NIC, storage and service workflow", "002-auto.sh"),
    "performance": ("Debian VM health dashboard, owner diagnostics and network trials", "001-start.sh"),
    "cold": ("Debian guided disk inspection and backup", "006-vm-backup.sh", "guide"),
    "recovery": ("Debian restore rehearsal menu", "007-vm-restore.sh"),
    "kvm": ("Debian KVM preview, apply, verification or rollback", "005-kvm-fix.sh"),
    "shutdown": ("Debian pre-reboot readiness and graceful stop", "003-pre-reboot.sh"),
    "resources": ("Debian change CPUs, RAM, network adapters or guest storage", "009-resources.sh"),
    "sessions": ("Debian VM session diagnosis and owner recovery", "009-resources.sh", "--sessions"),
    "power": ("Debian guarded stop, restart, CPU change or emergency stop", "009-resources.sh", "--power"),
}
HOST = {"inspect": "Inspect one registered VM", "create": "Create a headless VM",
        "start": "Start headless", "stop": "Graceful ACPI shutdown",
        "backup": "Portable offline ZIP backup", "restore": "Portable ZIP restore rehearsal",
        "retire": "Delete registration, destroy to quarantine, purge or recover"}
CLIENT = {"full": "End-to-end host, guest and application checks over SSH",
          "health": "Application checks only (SSH, Webmin, websites, databases, apps)",
          "availability": "Guest availability (SSH, Webmin and hosted applications)"}
COMMON = {"diagnose": "Python, platform and role diagnostics", "test": "Run portable self-tests"}
LABELS = dict(COMMON, **HOST, **CLIENT, **{k: v[0] for k, v in DEBIAN.items()})
LABELS["configure"] = "Offline CPU, RAM or adapter 1 cable change"
LABELS["local"] = "Check local guest service endpoints and database profiles"
LABELS["suite"] = "Run complete Debian test suite with disposable files"
ACTION_ICONS = {
    "configure": "\U0001f527",
    "diagnose": "🔍", "inspect": "📋", "create": "🆕", "start": "🟢", "stop": "🛑",
    "backup": "💾", "restore": "📦", "retire": "🗑️", "audit": "🔎", "legacy": "🧰",
    "performance": "📊", "cold": "💽", "recovery": "♻️", "kvm": "🔩", "shutdown": "🔌",
    "resources": "🔧", "sessions": "🔐", "power": "⚡", "suite": "🧪", "test": "✅",
    "full": "🌐", "health": "🩺", "availability": "📡", "local": "💻",
}
ROLE_ICONS = {"host": "🖥️", "guest": "💻", "client": "🌐"}
ERRORS = (ValueError, OSError, KeyError, ET.ParseError, subprocess.SubprocessError, zipfile.BadZipFile)


def on_debian():
    return platform.system() == "Linux" and Path("/etc/debian_version").exists()


def menu(role):
    actions = ["diagnose"]
    if role == "host":
        actions.extend(HOST)
        if on_debian() and sys.version_info >= (3, 9):
            actions += list(DEBIAN)
        actions.append("configure")
        if "audit" in actions:
            actions.append("suite")
    elif role == "client":
        actions.extend(CLIENT)
    else:
        actions.append("local")
    return actions + ["test"]


def local(role):
    print("Read-only checks on", socket.gethostname(), "as", ROLES[role])
    with activity("Running read-only checks"):
        result = diagnosis.inspect(role)
    diagnosis.display(result)
    return result


def remote(role, interactive=False):
    field = "remote" if role == "host" else "client"
    target = hints.prompt(f"Trusted {role} SSH alias or user@host", hints.get("client", field))
    if not target:
        print(role, "skipped. Run the matching local role there if remote Python is unavailable.")
        return False
    target = health.ssh_target(target)
    runtime = input("Remote interpreter [python3], python or py -3: ").strip() or "python3"
    vm.need(runtime in ("python3", "python", "py -3"), "Choose a listed interpreter.")
    print("Read-only", role, "probe. Using existing SSH identity. No software installed.")
    if not setup_tools.locate("ssh") and not setup_tools.setup("ssh"):
        return False
    with nullcontext() if interactive else activity("Running remote checks"):
        result = subprocess.run(["ssh", "-T", *health.ssh_options(interactive),
                                 "--", target, runtime + " -B - " + role],
                                input=(HERE / "diagnosis.py").read_bytes(), capture_output=True,
                                timeout=130 if interactive else 70, env=dict(os.environ, SSH_ASKPASS_REQUIRE="never"))
    vm.need(result.returncode == 0, "SSH or Python failed. Check the profile, key and Python from that role.")
    report = json.loads(result.stdout)
    vm.need(isinstance(report, dict) and report.get("Role") == role and
            isinstance(report.get("Findings"), list), "Unexpected remote response.")
    hints.remember("client", **{field: target})
    diagnosis.display(report)
    return not report["Findings"]


def client_flow(action, state, resume):
    incomplete = False
    interactive = prompt.confirm("Type LOGIN to allow OpenSSH terminal prompts, Enter for existing keys only: ", "LOGIN")
    if action == "full":
        if not prompt.confirm("Type DIAGNOSE to run read-only scripts on your approved SSH aliases: ", "DIAGNOSE"):
            return 2
        for role in ("host", "guest"):
            state.save(action, "pending", role.title())
            try:
                if not remote(role, interactive):
                    incomplete = True
            except ERRORS:
                print("Review", role, "SSH trust, login and interpreter. Use that role locally if needed.")
                incomplete = True
    status = health.main(lambda section: state.save(action, "pending", section), resume, interactive,
                         install=setup_tools.ensure, availability=action == "availability")
    if incomplete:
        print("Remote checks incomplete. Resolve host findings first, then guest and client findings.")
    return status or (2 if incomplete else 0)


@activity("Running self-tests")
def tests(full):
    suite = ["discover", "-s", str(HERE)] if full else [
        "test_prompt_defaults", "test_remote_host", "test_application_health", "test_console_ui", "test_workflow", "test_portable_vm", "test_portable_settings", "test_install_media", "test_job_history", "test_setup_tools"]
    result = subprocess.run([sys.executable, "-B", "-E", "-s", "-m", "unittest", *suite],
                            cwd=str(HERE), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                            env={k: v for k, v in os.environ.items() if k != hints.ENV})
    print(result.stderr if result.returncode else "\n".join(result.stderr.splitlines()[-3:]))
    return result.returncode


def debian(action, selected=None):
    script, *args = DEBIAN[action][1:]
    if action != "performance":
        vm.need(os.geteuid() == 0, "Relaunch as the host administrator for this Debian-only action.")
    if action == "resources" and selected:
        args.append(selected)
    if action == "kvm":
        choices = ["preview", "verify", "post-boot", "apply", "rollback"]
        args = [choices[prompt.choose("KVM operation", choices)]]
    if action == "audit" and prompt.confirm("Type KVM for host-only audit, Enter for VM and service: ", "KVM"):
        args.append("--kvm-only")
    return subprocess.run(["/bin/bash", str(HERE / script), *args], cwd=str(HERE)).returncode


def execute(role, action, state, resume=""):
    if action in CLIENT or action == "local":
        return client_flow(action, state, resume)
    if action in ("test", "suite"):
        return tests(action == "suite")
    if action == "diagnose":
        return 2 if local(role)["Findings"] else 0
    if action in DEBIAN:
        return debian(action)
    vm.need(role == "host", "Host action unavailable.")
    if action != "inspect":
        hints.confirm_host()
    if action == "create":
        vm.create(state.job)
    elif action in ("retire", "restore"):
        {"retire": vm.retire, "restore": vm.rehearse}[action]()
    elif action in HOST or action == "configure":
        uid, data = vm.pick()
        if getattr(state, "job", None):
            state.job.update("Selected VM", uuid=uid)
        if action == "inspect" and "resources" in menu(role):
            if prompt.confirm("Type CHANGE to review resources and backup options for this VM, Enter returns: ", "CHANGE"):
                if not prerequisites("resources"):
                    return 2
                state.save("resources", "pending", "")
                return debian("resources", uid)
        if action == "configure":
            import portable_settings
            portable_settings.configure(uid, data)
        elif action in ("start", "stop"):
            if on_debian():
                vm.need(Path(data["CfgFile"]).stat().st_uid == os.geteuid(),
                        "Use the VM settings owner. Run Debian VM session diagnosis and owner recovery first.")
            vm.power(uid, action == "start")
        elif action == "backup":
            vm.backup(uid, data)
    return 0


def advice(role, report, last, status):
    if status == "paused":
        return "Use R to reopen the last menu with fresh prompts or select another step."
    if last == "power":
        return "Audit with option 17. Verify guest services from the workstation. Never repeat an interrupted action blindly."
    if last == "sessions" and status == "complete":
        return "Review the verified VM state. Use 16 for resource changes or 18 for power actions."
    if last == "sessions":
        return "Check guest availability on your usual workstation (3 then 4). Resolve any session conflict before starting."
    if last == "resources" and status == "complete":
        return "Inspect the saved settings with 2. For an offline VM use 18 then 4 only after verifying disk release."
    if last == "resources" and status != "complete":
        return "Review the session audit. For guest availability, run the launcher on your usual workstation (3 then 4)."
    if last in ("cold", "shutdown", "stop"):
        return "Recheck power state. A shutdown or interrupted backup can leave the VM off. Inspect before starting."
    if last in ("retire", "create"):
        return "Inspect registrations and any retained files. Do not retry a partial operation blindly."
    if last in ("recovery", "restore"):
        return "Review the private rehearsal copy and plan. Boot copies only on an isolated test host."
    if last == "backup":
        return "Rehearse the ZIP restore. Start the original guest separately if required."
    if last in ("start", "legacy", "kvm", "audit", "performance"):
        return "Recheck VM state, then use the guest role and trusted-client checks. Verify before any reboot."
    if role == "client":
        if last in CLIENT and status == "complete":
            return "Selected checks passed. Review data freshness and any untested transactions. Exit or rerun."
        return "Run end-to-end checks, or application checks only if you have no host SSH access."
    if role == "guest":
        return "Review loopback listeners and free space. Check services locally, then run the trusted client."
    if report.get("Registered under this account") == 0:
        return "Check the registration owner. Use Create only for a new VM."
    if report.get("Running UUIDs"):
        return "Inspect the intended VM. For live checks run the guest role and the trusted client."
    return "Inspect host availability and VM state first. On Debian use the post-boot audit if startup failed."


def utility(key, role=None):
    try:
        if key == "t":
            setup_tools.panel(role)
        else:
            repository.panel()
    except ERRORS as exc:
        print("Setup stopped.", ascii(str(exc)))


def prerequisites(action):
    if action in ("resources", "sessions", "power"):
        print("Checking Debian host tools before selecting a VM...")
        if os.geteuid() != 0:
            print("Open a host administrator shell and run ./start.sh again.")
            return False
    required = []
    if (action in HOST and action != "restore") or action == "configure":
        required.append("VBoxManage")
    if action in DEBIAN:
        required.append("bash")
        if action != "kvm":
            required += ["VBoxManage", "runuser"]
        if action in ("cold", "recovery"):
            required += ["lsblk", "findmnt", "umount", "mount", "tune2fs"]
        if action in ("cold", "shutdown", "legacy", "resources", "sessions", "power"):
            required += ["fuser", "systemctl"]
        if action == "cold":
            required += ["tar", "du"]
        if action in ("audit", "sessions", "resources", "power"):
            required.append("journalctl")
            if action == "audit":
                required.append("systemctl")
        if action == "kvm":
            required += ["modinfo", "modprobe", "lsinitramfs", "update-initramfs"]
        if action == "performance":
            required += ["ip"]
    for name in required:
        if not setup_tools.locate(name):
            print("Missing local dependency", name)
            if not setup_tools.setup(name):
                return False
    return True


def run(role, initial=None, home_menu=False, selected=None):
    actions = menu(role)
    state = State(role, actions)
    history = job_history.History(state.home)
    previous = state.read()
    report = local(role)
    last, status, resume = None, None, ""
    if previous:
        last, status = previous["step"], previous["status"]
        print("Last local step:", LABELS[last], status, previous["section"])
        if status not in ("complete", "paused"):
            resume = previous["section"]
            print("Recheck the selected target. A pending operation may already have changed it.")
    else:
        state.save("diagnose", "review" if report["Findings"] else "complete")
    while True:
        print("\nNext:", advice(role, report, last, status))
        if initial:
            action, initial = initial, None
        else:
            nav.location(ROLES[role])
            from runtime import ui as controls
            if controls.TTY:
                rows = [(str(i), ACTION_ICONS[k], LABELS[k]) for i, k in enumerate(actions, 1)]
                if last and status != "complete":
                    rows.append(("R", ">", "Reopen " + LABELS[last]))
                rows.extend([("H", ">", "Job history, search and resume"), ("T", ">", "Check software and install missing tools"),
                             ("G", ">", "Git clone, status, update or publish"), ("B", ">", "Role selection"),
                             ("M", ">", "Main menu"), ("0", ">", "Exit and keep checkpoint"), ("@", "?", "AI help")])
                selection = pick(controls, ROLES[role], rows, "b")
            else:
                for i, key in enumerate(actions, 1):
                    if key == "configure":
                        heading("Portable settings", "cpu")
                    elif key == "audit":
                        heading("Debian maintenance", "cpu")
                    elif key in ("suite", "test") and (key == "suite" or "suite" not in actions):
                        heading("Tests and tools", "info")
                    print(i, LABELS[key], icon=ACTION_ICONS[key])
                if last:
                    print("Last step", LABELS[last], "|", status)
                if last and status != "complete":
                    print("R  Reopen", LABELS[last], "with fresh prompts")
                print("H  Job history, search and resume", icon="\U0001f4da")
                print("T  Check software and install missing tools")
                print("G  Git clone, status, update or publish")
                print("B  Back to role selection", icon="🔙")
                print("M  Main menu", icon="🏠")
                print("0  Exit and keep checkpoint")
                print("@ AI help / customize")
                selection = input("Choose step: ").strip().lower()
            if selection == "@":
                from skill_ai import help_session
                help_session("virtualbox-operations")
                continue
            if selection == "0":
                return False
            if selection in ("b", "m"):
                return True
            if selection in ("t", "g"):
                try:
                    utility(selection, role)
                except nav.Jump as jump:
                    if jump.code == nav.MAIN:
                        return True
                continue
            if selection == "h":
                try:
                    selected = job_history.panel(history, LABELS, role)
                except nav.Jump:
                    return True
                except ERRORS as exc:
                    print("History unavailable.", ascii(str(exc)))
                    continue
                if not selected:
                    continue
                action = selected["action"]
            elif selection == "r" and last and status != "complete":
                selected = next((row for row in history.records() if row["role"] == role
                                 and row["action"] == last), None)
                if selected and selected["status"] == "success":
                    selected = None
                action = last
            elif selection in {str(n) for n in range(1, len(actions)+1)}:
                action = actions[int(selection)-1]
            else:
                continue
        prior, selected = selected, None
        if action not in actions:
            print("Step unavailable for this role or host.")
            continue
        if prior and prior["draft"].get("uuid"):
            print("Inspect this UUID before retrying", prior["draft"]["uuid"])
            if action == "create":
                print("Creation may have begun. Use 2 Inspect. Never repeat partial creation automatically.")
                continue
        if prior:
            print("Reopening", LABELS[action], "from", prior["stage"], "with fresh checks.")
        if not prerequisites(action):
            print("Step deferred. Choose T for setup or select another step.")
            continue
        nav.location(ROLES[role], LABELS[action])
        section = resume if action == last and not prior else ""
        if prior and prior["stage"] in ("Host", "Guest", "SSH", "Webmin", "Website", "Database", "Application"):
            section = prior["stage"]
        state.job = history.start(role, action, prior)
        if not prior:
            state.job.update(LABELS[action])
        result = None
        state.save(action, "pending", section)
        try:
            if action == "diagnose":
                report = local(role)
                result = 2 if report["Findings"] else 0
            else:
                result = execute(role, action, state, section)
            status = "complete" if result == 0 else "review"
        except nav.Jump as jump:
            result, status = jump.code, "review"
        except (KeyboardInterrupt, EOFError):
            state.save(action, "paused", section)
            raise
        except ERRORS as exc:
            if str(exc).lower().rstrip(".") == "cancelled":
                result = nav.PARENT
            print("Stopped.", ascii(str(exc)))
            status = "review"
        progress = state.read() or {}
        if action == "inspect" and progress.get("step") == "resources":
            action = "resources"
        last = action
        if result in (nav.PARENT, nav.MAIN):
            status = "paused"
        resume = progress.get("section", "") if status == "review" else ""
        if state.job.row["action"] != action:
            state.job.row["action"] = action
        state.job.finish({"complete": "success", "paused": "unfinished", "review": "failed"}[status])
        state.job = None
        state.save(action, status, resume)
        if result in (nav.PARENT, nav.MAIN):
            print("Left", LABELS[action], "without completing the step. R opens fresh prompts.")
            if result == nav.MAIN:
                return True
            continue
        print("Step", status, "— always verify the actual outcome before making changes.")


def pick(controls, title, rows, back):
    def read():
        key = controls.key()
        if key.isdigit() and any(row[0].startswith(key) and row[0] != key for row in rows):
            return key + input("Step " + key + " (remaining digits or Enter): ").strip()
        return key
    selected = controls.menu_key(title, rows, read).lower()
    return {"back": back, "main": back, "log": "z"}.get(selected, selected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=ROLES, nargs="?")
    parser.add_argument("--health", action="store_true", help="Go directly to trusted-client health prompts")
    parser.add_argument("--all", action="store_true", help="Run host, guest and application diagnosis from client")
    args = parser.parse_args()
    os.umask(0o077)
    prompt.enable_editing()
    setup_tools.refresh()
    print("VirtualBox Operations |", platform.system(), platform.machine(), "| Python", platform.python_version())
    from runtime import UI, Jump
    events = UI('virtualbox-operations')
    previous = events.data.get("role")
    last_role = args.role or (previous if isinstance(previous, str) and previous in ROLES else None)
    remote_role = events.data.get("remote_role")
    if args.health or args.all:
        last_role = "client"
        vm.need(args.role in (None, "client") and not (args.health and args.all), "Choose a single client flow.")
        if not run("client", "health" if args.health else "full"):
            return
    elif args.role and not run(args.role):
        return
    while True:
        from runtime import ui as controls
        roles = [(str(i), ROLE_ICONS[k], ROLES[k]) for i, k in enumerate(ROLES, 1)]
        if controls.TTY:
            rows = list(roles)
            rows.extend([("4", ">", "Remote physical host over SSH / SCP"), ("5", ">", "Remote guest VM over SSH / SCP")])
            if remote_role in ("4", "5") or last_role:
                rows.append(("R", ">", "Return to previous role"))
            rows.extend([("H", ">", "Job history, search and resume"), ("T", ">", "Check software and install missing tools"),
                         ("G", ">", "Git clone, status, update or publish"), ("F", ">", "Forget saved role and defaults"),
                         ("7", ">", "Guided local role review"), ("8", ">", "Run history"),
                         ("9", ">", "Latest run log"), ("Z", ">", "Session logs"), ("X", ">", "Exit (0 also exits)"), ("@", "?", "AI help")])
            key = pick(controls, "VirtualBox Operations", rows, "x")
        else:
            print("\nVirtualBox Operations")
            for number, role in enumerate(ROLES, 1):
                print(number, ROLES[role], icon=ROLE_ICONS[role])
            print("4 Remote physical host over SSH / SCP", icon="🌐")
            print("5 Remote guest VM health over SSH / SCP", icon="🩺")
            if remote_role in ("4", "5"):
                print("R Return to remote", "guest" if remote_role == "5" else "physical host")
            elif last_role:
                print("R Return to", ROLES[last_role], icon="🔄")
            print("H Job history, search and resume", icon="\U0001f4da")
            print("T Check software and install missing tools on this machine")
            print("G Git clone, status, update or publish")
            print("F Forget saved role and input defaults")
            print("7 Guided local role review | 8 Run history | 9 Latest run log")
            print("Z Read-only session logs")
            print("X Back to skills (0 also exits)" if os.getenv("SKILL_RETURN_TO") else "0 Exit (X also exits)")
            print("@ AI help / customize")
            key = input("Choose your role or setup: ").strip().lower()
        if key in ("8", "9"):
            events.history(key == "9")
            continue
        if key == "7":
            try:
                key = events.guided("VirtualBox Operations", roles)
            except Jump:
                continue
            if not key:
                continue
        if key == "@":
            from skill_ai import help_session
            help_session("virtualbox-operations")
            continue
        if key in ("0", "x"):
            return
        if key == "f":
            hints.forget()
            remote_role = ""
            events.remember("remote_role", "")
            events.remember("role", "")
            last_role = None
            continue
        if key in ("z", "\x07"):
            try:
                events.viewer()
            except Jump:
                pass
            continue
        if key in ("1","2","3","4","5","r","h","t","g"):
            events.begin_run(key)
            events.event({"1":"host","2":"guest","3":"client","4":"remote_host","5":"remote_guest",
                          "r":"resume","h":"history","t":"setup","g":"git"}[key])
        if key == "h":
            try:
                row = job_history.panel(job_history.History(), LABELS)
                if row and row["role"] in ROLES and row["action"] in menu(row["role"]):
                    last_role = row["role"]
                    if not run(last_role, row["action"], selected=row):
                        return
            except nav.Jump:
                continue
            except ERRORS as exc:
                print("History unavailable.", ascii(str(exc)))
            continue
        if key == "r" and remote_role in ("4", "5"):
            key = remote_role
        if key in ("4", "5"):
            remote_role = key
            events.remember("remote_role", key)
            import remote_host
            try:
                remote_host.panel("guest" if key == "5" else "host")
            except nav.Jump:
                continue
            except ERRORS as exc:
                print("Remote operation stopped.", ascii(str(exc)), kind="warn")
            continue
        if key in ("t", "g"):
            try:
                utility(key)
            except nav.Jump:
                continue
        elif key in ("1", "2", "3") or (key == "r" and last_role):
            if key != "r":
                last_role = list(ROLES)[int(key)-1]
            remote_role = ""
            events.remember("remote_role", "")
            events.remember("role", last_role)
            if not run(last_role, home_menu=True):
                return


if __name__ == "__main__":
    try:
        with hints.session(persistent=True):
            main()
    except (EOFError, KeyboardInterrupt):
        print("Stopped. Open H Job history to review unfinished steps. No action will automatically repeat.", file=sys.stderr, kind="error")
        sys.exit(1)
    except ERRORS as exc:
        print("Stopped.", ascii(str(exc)), file=sys.stderr, kind="error")
        sys.exit(1)

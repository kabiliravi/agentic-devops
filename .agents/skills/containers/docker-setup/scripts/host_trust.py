# SPDX-License-Identifier: GPL-3.0-only
"""Run on the confirmed Linux Docker daemon host, never inside the build job."""
import json
import sys
import os
from pathlib import Path
import platform
import re
import shlex
import stat
import subprocess
import tempfile

DEST = Path("/etc/ssh/ssh_known_hosts")
DOCKER = "/usr/bin/docker"
KEYGEN = "/usr/bin/ssh-keygen"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def command(argv, data=None):
    result = subprocess.run(argv, input=data, capture_output=True, timeout=45, cwd="/")
    return result.returncode, result.stdout


def as_user(user):
    import pwd
    account = pwd.getpwnam(user)
    return ([] if account.pw_uid == os.geteuid() else
            ["/usr/bin/sudo","-n","-H","-u",user,"--"]), Path(account.pw_dir)


def daemon(prefix):
    check(not any(os.getenv(k) for k in ("DOCKER_HOST","DOCKER_CONTEXT","DOCKER_CONFIG")),
          "Docker override detected. Confirm the effective Jenkins endpoint manually.")
    check(not Path("/.dockerenv").exists() and not Path("/run/.containerenv").exists(),
          "Run directly on the Linux daemon host.")
    docker = prefix+[DOCKER]
    code, context = command(docker+["context","show"])
    check(not code, "Cannot run docker context show as the executor. Check /usr/bin/docker and sudo permission to run as that account.")
    check(context.strip()==b"default","Custom Docker context. Verify the actual daemon before continuing.")
    code, endpoint = command(docker+["context","inspect","default","--format",'{{.Endpoints.docker.Host}}'])
    check(not code and endpoint.strip()==b"unix:///var/run/docker.sock","Remote or custom socket. Confirm the daemon host manually.")
    code, name = command(docker+["info","--format","{{.Name}}"])
    check(not code, "Docker info failed as the executor. Check the service and socket access using Docker setup > A.")
    check(name.strip()==platform.node().encode(),"Daemon hostname mismatch. Verify the Jenkins node and daemon.")
    print("Verified local Docker endpoint and daemon name:",platform.node())
    return docker


def trusted(data, host, fingerprint):
    check(0<len(data)<=1048576 and b"PRIVATE KEY" not in data and b"\x00" not in data,
          "Expected a nonempty approved public known_hosts file up to 1 MiB.")
    check(re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9.-]{0,252}|\[[A-Za-z0-9][A-Za-z0-9.-]*\]:[0-9]{1,5})",host),
          "Enter a host name, IPv4 or [host]:port.")
    check(re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}",fingerprint),"Enter the independent SHA256 host-key fingerprint.")
    with tempfile.NamedTemporaryFile() as f:
        f.write(data)
        f.flush()
        code, matches = command([KEYGEN,"-F",host,"-f",f.name])
    check(not code,"Expected SSH destination missing. Verify hostname and port.")
    for line in matches.splitlines():
        if line.startswith((b"#",b"@")) or len(line.split()) < 3:
            continue
        public = b" ".join(line.split()[1:3])+b"\n"
        code, out = command([KEYGEN,"-E","sha256","-lf","-"],public)
        if not code and fingerprint.encode() in out.split():
            return
    raise ValueError("Fingerprint does not match the selected destination. Stop and verify with its owner.")


def inspect(path):
    if not os.path.lexists(path):
        print("Missing:",path)
        return False
    info = path.lstat()
    print(path, "uid/gid",info.st_uid,info.st_gid,"mode",oct(stat.S_IMODE(info.st_mode)),"bytes",info.st_size)
    check(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==info.st_gid==0
          and stat.S_IMODE(info.st_mode)==0o644 and 0<info.st_size<=1048576,
          "Existing file, link, permissions or size require administrator review. Nothing overwritten.")
    return True


# Fixed script and paths. Only reviewed public data is sent on stdin.
INSTALL = """set -eu
test -d /etc/ssh && test ! -L /etc/ssh || exit 2
test "$(stat -c %u /etc/ssh)" = 0 || exit 2
test -z "$(find /etc/ssh -maxdepth 0 -perm /022 -print)" || exit 2
umask 077
tmp=$(mktemp /etc/ssh/.jenkins-hosts.XXXXXXXX)
trap 'rm -f -- "$tmp"' EXIT
cat > "$tmp"
test -s "$tmp"
chown root:root "$tmp"
chmod 0644 "$tmp"
ln -T -- "$tmp" /etc/ssh/ssh_known_hosts
"""


def handoff():
    if sys.argv[1:] == ["--on-target"]:
        path = Path(__file__).resolve().parents[1]/"bind-hints.json"
        if os.environ.get("SKILL_REMOTE_STAGE") != "1" or not path.is_file() or path.is_symlink():
            return None
        raw = path.read_text("utf8")
    else:
        raw = os.environ.pop("SKILL_BIND_HINTS", None)
    if raw is None:
        return None
    hints = json.loads(raw)
    check(isinstance(hints, dict) and all(
        isinstance(v,str) and ((k in ("host","image","user") and re.fullmatch("[A-Za-z0-9_./:@-]{1,255}",v))
                               or (k == "fingerprint" and re.fullmatch("SHA256:[A-Za-z0-9+/]{43}",v)))
        for k,v in hints.items()), "Invalid repair suggestions.")
    return hints


def fetch_verified(host, fingerprint):
    """Fetch one host's public keys. Keep only the independently verified key."""
    match = re.fullmatch(r"\[([A-Za-z0-9][A-Za-z0-9.-]{0,252})\]:([0-9]{1,5})", host)
    name, port = match.groups() if match else (host, "22")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",name) and 0 < int(port) <= 65535,
          "Use a single SSH destination or [hostname]:port.")
    check(re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}",fingerprint), "Expected an independent SHA256 fingerprint.")
    code, output = command(["/usr/bin/ssh-keyscan","-T","8","-p",port,name])
    check(not code and output, "No public key received. Check the SSH port, DNS and firewall.")
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 3 or parts[1] not in (b"ssh-ed25519", b"ssh-rsa", b"ecdsa-sha2-nistp256",
                                               b"ecdsa-sha2-nistp384", b"ecdsa-sha2-nistp521"):
            continue
        entry = b" ".join([host.encode("ascii"), *parts[1:]]) + b"\n"
        try:
            trusted(entry, host, fingerprint)
        except ValueError:
            continue
        return entry
    raise ValueError("No offered key matched the independent fingerprint. Stop and contact the destination owner.")


def choose_source(ui, host):
    while True:
        action = ui.menu("SSH trust for " + host + " / missing system file", [
            ("B", "<", "Back without installing"),
            ("F", ">", "Fetch the public key from this destination and match the fingerprint"),
            ("P", ">", "Use a reviewed public known_hosts file on this daemon host"),
            ("H", "?", "Explain host keys and system-wide trust")])
        if action == "B":
            return ""
        if action == "F":
            return "FETCH"
        if action == "P":
            return ui.ask("Absolute public known_hosts path on this Linux host")
        print("The build uses this file to recognize the deployment server. It is not a login key.")
        print("F contacts only the named SSH destination. A mismatch stops installation.")
        print("P trusts every entry system-wide. Prefer a reviewed managed file for multiple destinations.")


def destination(ui, suggested):
    """Keep correcting the destination locally without reconnecting."""
    connection = os.getenv("SSH_CONNECTION","").split()
    daemon_names = {platform.node().lower(), "localhost", "127.0.0.1"}
    if len(connection) == 4:
        daemon_names.add(connection[2])
    while True:
        raw = ui.ask("Deployment host (host or host:port, B cancels)", default=suggested).strip()
        if not raw or raw.upper()=="B":
            return ""
        match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9.-]{0,252})(?::([0-9]{1,5}))?", raw)
        if not match:
            match = re.fullmatch(r"\[([A-Za-z0-9][A-Za-z0-9.-]{0,252})\]:([0-9]{1,5})",raw)
        if not match or not 1 <= int(match[2] or 22) <= 65535:
            print("Enter a DNS name or IPv4 address with an optional port from 1 to 65535.")
            continue
        name, port = match[1], int(match[2] or 22)
        host = name if port == 22 else f"[{name}]:{port}"
        if (suggested and host != suggested) or name.lower() in daemon_names:
            print("Entered:",host,"| Jenkinsfile suggestion:",suggested or "unknown")
            print("Use the exact deployment name from SSH/SCP, even when it resolves to this daemon.")
            if ui.ask("Type USE to confirm this destination, Enter to correct it") != "USE":
                continue
        print("SSH trust lookup:",host)
        return host


def local_pin():
    """Use the authenticated daemon's public host key only for a confirmed shared host."""
    path = Path("/etc/ssh/ssh_host_ed25519_key.pub")
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
          "Expected a root-managed Ed25519 public host key. Use an approved fingerprint.")
    code, output = command([KEYGEN,"-E","sha256","-lf",str(path)])
    fields = output.split()
    check(not code and len(fields)>1 and re.fullmatch(rb"SHA256:[A-Za-z0-9+/]{43}",fields[1]),
          "Unable to read the daemon's public host fingerprint.")
    return fields[1].decode("ascii")


def repair_session(ui, hints):
    """Retry only after explicit input, with fresh host checks and approvals."""
    while True:
        ui.begin_run("K")
        if guide(ui, hints) != "stopped":
            ui.ask("Enter to return to Jenkins. Rebuild only after a smoke test PASS")
            return
        if ui.ask("R to retry checks on this connection, Enter returns to Jenkins").strip().upper() != "R":
            return


def guide(ui, hints=None):
    guided = hints is not None
    hints = hints or {}
    stage = "executor login and sudo validation"
    try:
        node = platform.node()
        print("1/4 | Verify Docker on Linux host:", node, "| Compare with the actual Jenkins executor and Docker daemon.")
        user = ui.ask("Jenkins executor OS user",default="jenkins")
        check(re.fullmatch("[a-z_][a-z0-9_-]{0,31}",user),"Invalid OS account.")
        if os.geteuid() and ui.ask("Type SUDO for server admin access (separate from SSH), Enter uses existing access")=="SUDO":
            check(subprocess.run(["/usr/bin/sudo","-v"],timeout=90).returncode==0,"Sudo validation failed.")
        # sudo -v caches authorization. Python still runs as the SSH login.
        # The executor's private SSH directory is unrelated to this system mount.
        prefix, _ = as_user(user)
        stage = "Docker endpoint check"
        print("Checking Docker as", user, "| Confirm the build has no endpoint overrides.")
        docker = daemon(prefix)
        stage = "system SSH directory and trust file inspection"
        check(DEST.parent.resolve()==DEST.parent and DEST.parent.is_dir()
              and DEST.parent.stat().st_uid==0 and not DEST.parent.stat().st_mode & 0o022,
              "Check SSH directory type, ownership and permissions.")
        exists = inspect(DEST)
        if ui.ask("Confirm Docker daemon hostname (Enter stops)", suggest=node) != node:
            return
        print("2/4 | Verify the pipeline SSH destination, not the Docker host or Jenkins URL.")
        host = destination(ui,hints.get("host",""))
        if not host:
            return
        stage = "deployment host fingerprint selection"
        fingerprint = hints.get("fingerprint") if host == hints.get("host") else None
        automatic = bool(fingerprint)
        if fingerprint:
            print("Comparing approved workstation fingerprint for",host,fingerprint)
        else:
            print("If the deployment server IS this verified machine, type LOCAL to read its public key.")
            print("For a different server use its owner-approved fingerprint. Never paste private keys.")
            print("Destination console: ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub")
            fingerprint = ui.ask("LOCAL or independent SHA256 fingerprint (Enter stops)").strip()
            if not fingerprint:
                return
            if fingerprint.upper()=="LOCAL":
                fingerprint = local_pin()
                automatic = True
                print("Comparing", node, "public key against",host,fingerprint)
        print("3/4 | Check system trust. Existing files will never be replaced.")
        stage = "public host-key verification"
        if not exists:
            if automatic:
                print("Checking the offered public key before proposing any installation.")
                choice = "FETCH"
            elif guided:
                choice = choose_source(ui, host)
            else:
                print("FETCH requests public keys from",host,"and keeps only a matching key. Enter cancels.")
                choice = ui.ask("FETCH or absolute public known_hosts file on this Linux host")
            if not choice:
                return
            if choice == "FETCH":
                data = fetch_verified(host, fingerprint)
                print("Matched one public key for",host,fingerprint)
            else:
                source = Path(choice)
                check(source.is_absolute() and source.resolve()==source and source.is_file()
                      and source.stat().st_size<=1048576,"Select an approved local regular file.")
                data = source.read_bytes()
                trusted(data,host,fingerprint)
                print("Only one destination was verified here. Review the complete file independently.")
            print("Create",DEST,"on",node,"root:root 0644. ALL entries become system-wide trust.")
            print("Rollback requires host owner review and removal of this unchanged new file only.")
            if ui.ask("Type INSTALL "+node+" to approve the entire file")!="INSTALL "+node:
                return
            stage = "system trust installation and read-back"
            elevated = [] if os.geteuid()==0 else ["/usr/bin/sudo","-n","--"]
            check(daemon(prefix)==docker,"Host changed.")
            code,_ = command(elevated+["/bin/sh","-c",INSTALL],data)
            check(not code and inspect(DEST) and DEST.read_bytes()==data,
                  "Installation not verified. Check privileges and destination before retrying.")
        stage = "installed system trust verification"
        trusted(DEST.read_bytes(),host,fingerprint)
        code,_ = command(prefix+["/usr/bin/test","-r",str(DEST)])
        check(not code,"Executor cannot read the installed file.")
        ui.event("ssh_trust_verified")
        print("Host entry and executor read access verified. No service restart requested.")
        print("4/4 | Test only the mount in a local image. No network, image pull, deployment or rebuild.")
        stage = "local image inspection and mount test"
        image = ui.ask("Approved local image and tag, type SKIP to skip smoke test",default=hints.get("image",""))
        if not image or image == "SKIP":
            return
        check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:@-]{0,254}",image),"Invalid image reference.")
        code,image_id = command(docker+["image","inspect","--format","{{.Id}}",image])
        check(not code and re.fullmatch(rb"sha256:[a-f0-9]{64}",image_id.strip()),"Local image missing or inaccessible. No pull attempted.")
        identity = ui.ask("Effective container user[:group], type DEFAULT for image default",default=hints.get("user",""))
        if identity == "DEFAULT":
            identity = ""
        check(not identity or re.fullmatch(r"[\w.-]+(:[\w.-]+)?",identity),"Invalid user.")
        args = docker+["run","--rm","--pull=never","--network=none","--read-only","--cap-drop=ALL",
                      "--security-opt=no-new-privileges","--entrypoint=/bin/sh",
                      "--mount",f"type=bind,src={DEST},dst={DEST},readonly"]
        if identity:
            args += ["--user",identity]
        args += [image_id.strip().decode(),"-c",f"test -f {DEST} && test -s {DEST} && test -r {DEST}"]
        print(shlex.join(args))
        if ui.ask("Type SMOKE to create a temporary container on "+node)!="SMOKE":
            return
        code,_ = command(args)
        check(not code,"Container test failed. Check shell, image user and mount permissions.")
        ui.event("mount_verified")
        print("PASS | Read-only mount readable. Return to Jenkins R and review parameters before one approved rebuild.")
        return
    except PermissionError as exc:
        target = ascii(str(exc.filename)) if exc.filename else "requested resource"
        print("Permission denied during", stage, "|", target)
        print("Verify the login, executor and authorized access. Do not loosen private SSH permissions.")
    except FileNotFoundError as exc:
        print("Missing file or executable:", exc.filename, "| Check the approved path and OpenSSH client tools.")
    except KeyError:
        print("Executor OS account not found. Verify this is the build node and confirm the service account.")
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        print("Stopped during",stage,"|",str(exc) if isinstance(exc,ValueError) else type(exc).__name__,
              "| Inspect host state before retrying. Never bypass SSH host verification.")
    ui.event("trust_check_stopped")
    return "stopped"

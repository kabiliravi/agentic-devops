# SPDX-License-Identifier: GPL-3.0-only
"""Run on the confirmed Linux Docker daemon host, never inside the build job."""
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
    result = subprocess.run(argv, input=data, capture_output=True, timeout=45)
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
    check(not code and context.strip()==b"default","Expected local default Docker context. Check login, socket and sudo access.")
    code, endpoint = command(docker+["context","inspect","default","--format",'{{.Endpoints.docker.Host}}'])
    check(not code and endpoint.strip()==b"unix:///var/run/docker.sock","Remote or custom socket. Confirm the daemon host manually.")
    code, name = command(docker+["info","--format","{{.Name}}"])
    check(not code and name.strip()==platform.node().encode(),"Daemon unavailable or hostname mismatch. Verify the Jenkins node and daemon.")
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


def guide(ui):
    try:
        node = platform.node()
        print("Linux host:", node, "| Compare with the actual Jenkins executor and Docker daemon.")
        user = ui.ask("Jenkins executor OS user",default="jenkins")
        check(re.fullmatch("[a-z_][a-z0-9_-]{0,31}",user),"Invalid OS account.")
        if os.geteuid() and ui.ask("Type SUDO for local sudo validation if required, Enter uses existing access")=="SUDO":
            check(subprocess.run(["/usr/bin/sudo","-v"],timeout=90).returncode==0,"Sudo validation failed.")
        prefix, home = as_user(user)
        print("Executor home:", home, "| personal known_hosts present:",(home/".ssh/known_hosts").is_file())
        print("This check uses the account's default context. Confirm the build has no endpoint overrides.")
        docker = daemon(prefix)
        check(DEST.parent.resolve()==DEST.parent and DEST.parent.is_dir()
              and DEST.parent.stat().st_uid==0 and not DEST.parent.stat().st_mode & 0o022,
              "Check SSH directory type, ownership and permissions.")
        exists = inspect(DEST)
        if ui.ask("Type the verified daemon hostname to continue or Enter to stop") != node:
            return
        host = ui.ask("SSH deployment destination as used by the job, including [host]:port if needed")
        fingerprint = ui.ask("Independent SHA256 fingerprint from the destination owner")
        if not exists:
            source = Path(ui.ask("Absolute approved public known_hosts file on this Linux host"))
            check(source.is_absolute() and source.resolve()==source and source.is_file()
                  and source.stat().st_size<=1048576,"Select an approved local regular file.")
            data = source.read_bytes()
            trusted(data,host,fingerprint)
            print("Create",DEST,"on",node,"root:root 0644. ALL entries become system-wide trust.")
            print("Only one destination was verified here. Review the complete file independently.")
            print("Rollback requires host owner review and removal of this unchanged new file only.")
            if ui.ask("Type INSTALL "+node+" to approve the entire file")!="INSTALL "+node:
                return
            elevated = [] if os.geteuid()==0 else ["/usr/bin/sudo","-n","--"]
            check(daemon(prefix)==docker,"Host changed.")
            code,_ = command(elevated+["/bin/sh","-c",INSTALL],data)
            check(not code and inspect(DEST) and DEST.read_bytes()==data,
                  "Installation not verified. Check privileges and destination before retrying.")
        trusted(DEST.read_bytes(),host,fingerprint)
        code,_ = command(prefix+["/usr/bin/test","-r",str(DEST)])
        check(not code,"Executor cannot read the installed file.")
        print("Host entry and executor read access verified. No service restart requested.")
        image = ui.ask("Approved existing pipeline image and tag, Enter skips smoke test")
        if not image:
            return
        check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:@-]{0,254}",image),"Invalid image reference.")
        code,image_id = command(docker+["image","inspect","--format","{{.Id}}",image])
        check(not code and re.fullmatch(rb"sha256:[a-f0-9]{64}",image_id.strip()),"Local image missing or inaccessible. No pull attempted.")
        identity = ui.ask("Effective container user[:group], Enter uses image default")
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
        print("PASS | Read-only mount readable. Return to Jenkins R and review parameters before one approved rebuild.")
    except (ValueError,KeyError,OSError,subprocess.TimeoutExpired) as exc:
        print("Stopped |",str(exc) if isinstance(exc,ValueError) else type(exc).__name__,
              "| Inspect host state before retrying. Never bypass SSH host verification.")

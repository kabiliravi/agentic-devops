# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Create a password-locked deployment account using an existing Linux operator."""
import re
import shlex
import subprocess
import ssh_access as ssh

DEFAULT = "runsys-worker-sa"
REMOTE = r"""
import os, pwd, stat, subprocess, sys
from pathlib import Path
user, app = sys.argv[1:]
home = Path("/home")/user
tag = "Managed SSH deployment account"
def require(ok, msg):
    if not ok:
        sys.exit(msg)
def run(*args):
    subprocess.run(args, check=True)
def checked(path,uid):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid==uid and not st.st_mode & 0o022,
            "Review ownership or permissions of "+str(path))
checked(home.parent,0)
try:
    record = pwd.getpwnam(user)
except KeyError:
    require(not os.path.lexists(home),"Existing home requires administrator review.")
    run("useradd","-m","-U","-d",str(home),"-s","/bin/bash","-c",tag,user)
    record = pwd.getpwnam(user)
require(record.pw_uid>0 and record.pw_dir==str(home) and record.pw_gecos==tag and
        record.pw_shell=="/bin/bash","Unmanaged or incompatible account. No changes to it.")
checked(home,record.pw_uid)
require(set(os.getgrouplist(user,record.pw_gid))=={record.pw_gid} and record.pw_gid!=0,
        "Unexpected group membership. Review account.")
require(subprocess.check_output(["passwd","-S",user]).split()[1] in (b"L",b"LK"),
        "Expected locked password. Review account.")
run("id",user)
if app:
    unit = subprocess.check_output(["systemctl","show","-p","LoadState","--value",app+".service"])
    require(unit.strip()==b"not-found","Existing system unit detected. Review and retire it before migration.")
    for path in (Path("/systeminventors"), Path("/systeminventors/runsys.io")):
        path.mkdir(mode=0o755,exist_ok=True)
        checked(path,0)
    checked(Path("/var"),0)
    checked(Path("/var/log"),0)
    for path in (Path("/systeminventors/runsys.io")/app,Path("/var/log")/app):
        if not os.path.lexists(path):
            path.mkdir(mode=0o750)
            os.chown(path,record.pw_uid,record.pw_gid)
        checked(path,record.pw_uid)
    run("loginctl","enable-linger",user)
print("Verified deployment account",user,"on",os.uname().nodename)
"""


def provision(host,port,ask,confirm,menu=None,run_external=subprocess.run,default=DEFAULT,app=""):
    user = ask(f"New deployment service account [{default}] > ") or default
    if not re.fullmatch("[a-z][a-z0-9_-]{0,30}",user) or user=="root":
        raise ssh.AccessError("Choose a dedicated Linux account.")
    target = user+"@"+host
    ssh.validate(target,port)
    print("Destination",host,"port",port,"| Create or verify",user,"with a home, locked password and no sudo grants.")
    print("Optional RunSys setup creates application and log directories and enables persistent user services.")
    app = ask(f"RunSys application [{app or 'none'}] or - for account only > ") or app
    if app=="-":
        app=""
    if app and not re.fullmatch("runsys-[a-z0-9][a-z0-9-]{0,55}",app):
        raise ssh.AccessError("Expected runsys-application-name or -.")
    print("Use your existing SSH account with sudo on the DESTINATION. SSH and sudo may prompt separately.")
    operator, login = ssh.operator_login(host,"",ask,menu,port)
    if operator==user:
        raise ssh.AccessError("An existing administrator is required.")
    print("Review",target,"| operator",operator,"| application",app or "none")
    print("No SSH configuration or existing ownership changes. Partial setup may remain on failure.")
    confirm("CREATE",target+":"+str(port))
    command = "sudo -- /usr/bin/python3 -I -c "+shlex.quote(REMOTE)+" "+shlex.quote(user)+" "+shlex.quote(app)
    ssh.connect(operator+"@"+host,command,port=port,login_key=login,run_external=run_external)
    print("Next authorize a deployment public key using",operator,"as the existing SSH login.")
    return target,operator


def linux(console):
    ui=console.UI("linux-server-admin")
    def ask(prompt):
        return ui.ask(prompt.rstrip(" >"))
    def confirm(verb,value):
        if ask("Type "+verb+" "+value)!=verb+" "+value:
            raise ssh.AccessError("Cancelled.")
    try:
        provision(ask("Destination hostname or IPv4"),ask("SSH port [22]") or "22",ask,confirm)
    except (ssh.AccessError,OSError,subprocess.SubprocessError) as exc:
        print("Account unverified. Check SSH, sudo, Python and existing account or directory permissions.",type(exc).__name__)
    except console.Jump:
        return

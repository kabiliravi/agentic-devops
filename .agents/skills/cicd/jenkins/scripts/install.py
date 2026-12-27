# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import hashlib
import os
import platform
import re
from terminal import ask as input
import shutil
import socket
import subprocess
from pathlib import Path

from controller import Problem
from session import session


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install():
    host = socket.gethostname()
    print("Local machine", host, platform.system(), platform.machine())
    if input("Confirm local hostname (blank cancels): ") != host:
        return
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise Problem("Run under a dedicated unprivileged account.")
    java = shutil.which("java")
    if not java:
        raise Problem("Install a supported 64-bit JDK 21 or 25 on PATH first.")
    result = subprocess.run([java, "-version"], capture_output=True, timeout=12)
    version = re.search(rb'version "(21|25)[."]', result.stderr + result.stdout)
    if result.returncode or not version:
        raise Problem("Check java -version. This launcher targets JDK 21 or 25.")
    base = Path.home() / "jenkins-local"
    war = base / "jenkins.war"
    home = base / "home"
    print("Java", version[1].decode(), java, "| private installation", base)
    if base.is_symlink() or war.is_symlink() or home.is_symlink():
        raise Problem("Refusing linked installation paths.")
    fresh = not base.exists()
    if fresh:
        print("Get the matching LTS WAR and trusted SHA-256 from https://www.jenkins.io/download/")
        source = Path(session.ask("war", "Downloaded WAR path", automatic=False).strip('"'))
    else:
        if not war.is_file() or not home.is_dir():
            raise Problem("Existing incomplete installation. Inspect it manually. No overwrite.")
        source = war
    expected = input("Trusted release SHA-256: ").strip().lower()
    if not re.fullmatch("[a-f0-9]{64}", expected) or digest(source) != expected:
        raise Problem("Checksum mismatch. Obtain a verified release.")
    session.remember("war", str(source.resolve()))
    port = int(session.ask("port", "Local port", "8080"))
    if not 1024 <= port <= 65535:
        raise Problem("Choose a port from 1024 through 65535.")
    with socket.socket() as check:
        check.bind(("127.0.0.1", port))
    session.remember("port", str(port))
    url = f"http://127.0.0.1:{port}"
    action = "INSTALL" if fresh else "START"
    print(action, host, url, home)
    print("Foreground controller uses CPU, memory and disk. Existing jobs may resume and incur costs.")
    print("Stopping cannot reverse builds. Confirm private paths, backup and recovery access.")
    if input(f"Type {action} {host} to proceed: ", completion=f"{action} {host}") != f"{action} {host}":
        return
    session.stage("submitted")
    if fresh:
        base.mkdir(mode=0o700)
        home.mkdir(mode=0o700)
        with source.open("rb") as original, war.open("xb") as target:
            shutil.copyfileobj(original, target)
    if digest(war) != expected:
        raise Problem("Installed WAR failed verification. Do not start it.")
    print("Open", url, "when ready. Complete setup privately using the file")
    print(home / "secrets" / "initialAdminPassword")
    print("Use another terminal for option M and health checks. Leave this window open.")
    print("Use Jenkins safe exit after draining builds. Startup output suppressed to protect secrets.")
    status = subprocess.run([java, "-jar", str(war), "--httpListenAddress=127.0.0.1",
                             f"--httpPort={port}"], cwd=base,
                            env=dict(os.environ, JENKINS_HOME=str(home)),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("Controller exited with status", status.returncode)

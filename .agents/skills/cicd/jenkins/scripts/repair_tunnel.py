# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Temporary OpenSSH forwarding scoped to one credential repair."""
from contextlib import contextmanager
import queue
import re
import socket
import subprocess
import threading
import time

from controller import Controller, Problem
from terminal import ask, external_console, refresh


def wait_ready(proc):
    ready = queue.Queue()
    def read_marker():
        ready.put(proc.stdout.readline(80).strip())
    threading.Thread(target=read_marker, daemon=True).start()
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        try:
            if ready.get(timeout=0.2) == b"FORWARD_READY" and proc.poll() is None:
                return
            break
        except queue.Empty:
            continue
    raise Problem("SSH forwarding failed or timed out. Check host trust, SSH login and port.")


@contextmanager
def open_tunnel(original, pipeline=""):
    host = original.parts.hostname
    remote = original.parts.port or 80
    print(pipeline)
    print("Your computer -> machine running Jenkins",host,"| Jenkins web port",remote)
    print("This login opens a secure connection to the Jenkins API. Deployment access comes later.")
    print("Verify the host fingerprint against trusted inventory. Use your operating system account on the Jenkins machine.")
    user = ask(f"SSH username on Jenkins machine {host} (Enter cancels) > ").strip()
    if not user:
        yield None
        return
    port = ask("Jenkins machine SSH port [22] > ").strip() or "22"
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]{0,62}",user) or not re.fullmatch(
            "[0-9]{1,5}",port) or not 1 <= int(port) <= 65535:
        raise Problem("Invalid SSH username or port.")
    print("Verify",user+"@"+host,"port",port,"serves the same Jenkins on loopback.")
    if ask("Open temporary tunnel and verify current Jenkins login through it? [y/N] > ").lower() != "y":
        yield None
        return
    from skill_vault import ssh_login,ssh_verified,ssh_options,password_command
    with ssh_login(host,port,user):
        yield from _tunnel(original,host,port,user,remote,ssh_verified,ssh_options,password_command)


def _tunnel(original,host,port,user,remote,ssh_verified,ssh_options,password_command):
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            local = sock.getsockname()[1]
        args = ["ssh","-F","none","-N","-T","-p",port,"-o","ExitOnForwardFailure=yes",
                "-o","StrictHostKeyChecking=ask","-o","ConnectTimeout=15",
                "-o","ServerAliveInterval=15","-o","ServerAliveCountMax=2",
                "-o","PermitLocalCommand=yes","-o","LocalCommand=echo FORWARD_READY",
                "-L",f"127.0.0.1:{local}:127.0.0.1:{remote}",user+"@"+host]
        proc = subprocess.Popen(password_command(args),stdout=subprocess.PIPE,**ssh_options())
    except OSError as exc:
        raise Problem("Unable to start OpenSSH. Check ssh availability and local sockets.") from exc
    with external_console():
        try:
            from skill_progress import busy
            with busy('Opening SSH tunnel',prompt=not bool(ssh_options())):
                wait_ready(proc)
            ssh_verified()
            refresh()
            client = Controller(f"http://127.0.0.1:{local}"+original.parts.path)
            client.tunnel_process = proc
            client.health()
            client.auth = original.auth
            if not client.auth or client.read("whoAmI/","authenticated,name").get("authenticated") is not True:
                raise Problem("Jenkins login unverified. Sign in again before repair.")
            client.health()
            print("Jenkins API and authenticated session verified through SSH.")
            yield client
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            proc.stdout.close()
            print("Temporary SSH tunnel closed.")

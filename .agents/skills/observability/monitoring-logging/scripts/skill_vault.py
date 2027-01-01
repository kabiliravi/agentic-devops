# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""User-bound encrypted CLI credentials. No plaintext persistence or environment secrets."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


from datetime import date
import calendar
import re


def month_after(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def expiration(ask=input, today=None):
    """First local date on which the saved login cannot be reused."""
    today = today or date.today()
    default, limit = month_after(today, 1), month_after(today, 12)
    print("Local reuse stops at midnight on the chosen date. Provider expiry may be earlier.")
    while True:
        answer = ask(f"Expires [1 month {default}] | Y 1 year | C calendar | YYYY-MM-DD | X cancel > ").strip().upper()
        if answer in ("X", "Q"):
            return None
        if answer in ("", "1", "M"):
            return default
        if answer in ("Y", "12"):
            return limit
        if answer == "C":
            offset = 1
            while True:
                page = month_after(today, offset)
                print(calendar.month(page.year, page.month))
                choice = ask("Day number | P previous | N next | B back > ").strip().upper()
                if choice == "B":
                    break
                if choice in ("P", "N"):
                    offset = max(0, min(12, offset + (1 if choice == "N" else -1)))
                    continue
                if re.fullmatch("[0-9]{1,2}", choice):
                    answer = f"{page:%Y-%m}-{int(choice):02d}"
                    break
            if choice == "B":
                continue
        try:
            if re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", answer):
                selected = date.fromisoformat(answer)
                if today < selected <= limit:
                    return selected
        except ValueError:
            pass
        print(f"Choose a valid date after {today} through {limit}.")


def agent_lifetime(ask):
    import time
    until = expiration(ask)
    if until:
        return str(max(1, int(time.mktime(until.timetuple()) - time.time())))


class Expired(ValueError):
    pass


def _dpapi(data, scope, decrypt):
    import ctypes as ct
    from ctypes import wintypes as wt

    class Blob(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("data", ct.c_void_p)]

    raw = ct.create_string_buffer(data)
    entropy = ct.create_string_buffer(scope.encode("ascii"))
    source = Blob(len(data), ct.addressof(raw))
    extra = Blob(len(scope), ct.addressof(entropy))
    dest = Blob()
    dll = ct.WinDLL("crypt32", use_last_error=True)
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes = [ct.POINTER(Blob), ct.c_void_p, ct.POINTER(Blob), ct.c_void_p,
                   ct.c_void_p, wt.DWORD, ct.POINTER(Blob)]
    fn.restype = wt.BOOL
    if not fn(ct.byref(source), None, ct.byref(extra), None, None, 1, ct.byref(dest)):
        raise ct.WinError(ct.get_last_error())
    try:
        return ct.string_at(dest.data, dest.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.data))


def crypt(raw, scope, decrypt=False):
    if os.name == "nt":
        return _dpapi(raw, scope, decrypt)
    if sys.platform.startswith("linux"):
        cmd = ["/usr/bin/systemd-creds", "--user", "--name=" + scope]
        if not decrypt:
            cmd.append("--with-key=host")
        result = subprocess.run(cmd + ["decrypt" if decrypt else "encrypt", "-", "-"],
                                input=raw, capture_output=True, timeout=15)
        if result.returncode == 0 and result.stdout:
            return result.stdout
    raise OSError("No supported credential encryption backend.")


class Vault:
    """One encrypted account and secret per purpose and exact target."""
    def __init__(self, purpose, target, ask=input):
        self.ask = ask
        self.expires = None
        self.scope = hashlib.sha256(json.dumps([purpose, target]).encode()).hexdigest()
        self.path = Path.home()/".local/state/skill-cli-vault"/(self.scope + ".cred")
        self.mode = "once"
        self.purpose = purpose

    def check(self):
        root = self.path.parent
        if (root.is_symlink() or self.path.is_symlink() or
                (root.exists() and (root.resolve() != root or not root.is_dir() or
                 (os.name != "nt" and (root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077))))):
            raise OSError("Unsafe credential folder.")

    def status(self):
        """Show verified expiry only. Never use a displayed status to authorize a login."""
        if os.getenv("SKILL_NO_VAULT") == "1":
            return "Disabled"
        try:
            self.check()
            if not self.path.exists():
                return "Sign in"
            self.read()
            return "Encrypted to " + str(self.expires)
        except Expired:
            return "Expired"
        except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
            return "Unavailable"

    def read(self):
        self.expires = None
        self.check()
        if not self.path.is_file() or self.path.stat().st_size > 131072:
            raise OSError
        item = json.loads(crypt(self.path.read_bytes(), self.scope, True))
        if not isinstance(item,dict) or item.get("v") != 2:
            raise Expired("No expiry recorded. Replace this legacy credential.")
        if not all(isinstance(item.get(k),str) for k in ("created","until")):
            raise ValueError("Invalid credential dates.")
        until = date.fromisoformat(item["until"])
        created = date.fromisoformat(item["created"])
        if not created <= date.today() < until <= month_after(created,12):
            raise Expired("Credential expired. Authenticate again.")
        item = item.get("login")
        if not (isinstance(item, list) and len(item) == 2 and all(
                isinstance(value, str) and value and value.isprintable() for value in item)):
            raise ValueError
        self.expires = until
        return tuple(item)

    def write(self, account, secret, until=None):
        if not all(isinstance(v, str) and v and v.isprintable() for v in (account, secret)):
            raise ValueError
        today = date.today()
        until = until or month_after(today,1)
        if not today < until <= month_after(today,12):
            raise ValueError("Invalid expiration date.")
        raw = json.dumps(dict(v=2,created=str(today),until=str(until),login=[account, secret])).encode()
        if len(raw) > 16384:
            raise ValueError
        encrypted = crypt(raw, self.scope)
        if not encrypted or encrypted == raw or crypt(encrypted, self.scope, True) != raw:
            raise OSError("Encryption verification failed.")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.check()
        with tempfile.TemporaryDirectory(dir=self.path.parent) as tmp:
            stage = Path(tmp)/"encrypted"
            with stage.open("xb") as out:
                out.write(encrypted)
            stage.chmod(0o600)
            os.replace(stage, self.path)
        self.expires = until

    def choose(self):
        self.mode = "once"
        if not sys.stdin.isatty() or not sys.stdout.isatty() or os.getenv("SKILL_NO_VAULT") == "1":
            return
        try:
            self.check()
            if not self.path.exists():
                self.mode = "offer"
                return
            print(self.purpose, "|", self.status(), "| U use saved, N replace after verification, O enter once, F forget")
            key = self.ask("Credential [U] > ").strip().upper() or "U"
            if key == "U":
                return self.read()
            self.expires = None
            if key == "N":
                self.mode = "replace"
            elif key == "F":
                if self.ask("Type FORGET to remove the encrypted local entry > ") == "FORGET":
                    self.path.unlink()
                    print("Saved credential removed. Server credentials are unchanged.")
                    self.mode = "offer"
            elif key != "O":
                print("Using one-time entry.")
        except Expired as error:
            print(error)
            self.mode = "offer"
        except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
            print("Cannot open saved credential. Enter once or select N next time.")

    def verified(self, account, secret):
        if self.mode not in ("offer", "replace"):
            return
        mode, self.mode = self.mode, "once"
        if mode == "offer":
            print("Only save on a trusted account. Programs running as this OS user can reuse it.")
            if self.ask("Type SAVE to encrypt " + self.purpose + " for future sessions, Enter skips > ") != "SAVE":
                return
        try:
            until = expiration(self.ask)
            if until:
                self.write(account, secret, until)
                print("Encrypted credential saved for this OS account until",until)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if getattr(exc, "winerror", None):
                print("Windows error", exc.winerror, "| Check your Windows user profile and vault folder permissions.")
            print("Credential not saved. Check Windows DPAPI or Linux systemd-creds --user. No plaintext fallback.")

# Only the local OpenSSH client receives this temporary askpass configuration.
from contextlib import contextmanager
from contextvars import ContextVar

_login = ContextVar("ssh_login", default=None)


def ssh_options():
    current = _login.get()
    if not current:
        return {}
    return dict(executable=current[0], env=dict(os.environ, SSH_ASKPASS=current[1],
                SSH_ASKPASS_REQUIRE="force", DISPLAY="skill-local"))


def ssh_verified():
    current = _login.get()
    if current:
        current[2]()


def answer_password(scope, folder, prompt):
    if (sys.stdout.isatty() or os.getenv("SSH_ASKPASS_PROMPT") or
            not re.fullmatch(r"[^\r\n]+'s password:\s*", prompt, re.I)):
        return 1
    item = Vault("temporary", "")
    item.scope = scope
    item.path = Path(folder)/"login.cred"
    try:
        _, secret = item.read()
        sys.stdout.buffer.write(secret.encode("utf8") + b"\n")
        return 0
    except (ValueError, OSError, subprocess.SubprocessError):
        return 1


@contextmanager
def ssh_login(host, port, user, enabled=True):
    """Use only for interactive target logins to a previously trusted server."""
    import getpass
    import shlex
    import warnings
    if not (enabled and sys.stdin.isatty() and sys.stdout.isatty()) or os.getenv("SKILL_NO_VAULT") == "1":
        yield
        return
    item = Vault("SSH password", [host.lower(), int(port), user])
    saved = None
    if item.path.exists():
        try:
            saved = item.read()
        except (OSError, ValueError, subprocess.SubprocessError):
            print("SSH login expired or unavailable. Replace it or use normal SSH.")
        label = f"Enter uses encrypted login until {item.expires}" if saved else "Enter uses normal SSH"
        choice = input(f"{label} | O normal SSH | N replace | F forget | X cancel > ").strip().upper()
        if choice == "F":
            item.check()
            item.path.unlink(missing_ok=True)
            raise ValueError("Saved SSH password removed for this target across skills.")
        if choice == "X":
            raise ValueError("Login cancelled.")
        use = not choice and saved
        save = choice == "N"
    else:
        use = False
        save = input("Save SSH password encrypted for this host, port and user across skills? [y/N] > ").strip().lower() == "y"
    if not use and not save:
        yield
        return
    client = (Path(os.environ.get("ProgramFiles", "C:/Program Files"))/"Git/usr/bin/ssh.exe"
              if os.name == "nt" else Path("/usr/bin/ssh"))
    if not client.is_file():
        raise ValueError("Encrypted SSH needs Git for Windows OpenSSH or /usr/bin/ssh. Use normal SSH instead.")
    print("Password only, trusted hosts only. Use normal SSH for first contact, keys or MFA.")
    if save:
        try:
            sample = b"skill-vault backend test"
            probe = crypt(sample,item.scope)
            if not probe or probe==sample or crypt(probe,item.scope,True)!=sample:
                raise OSError
        except (OSError,subprocess.SubprocessError):
            raise ValueError("Encryption unavailable. Choose normal SSH or a key. No password saved.") from None
        until = expiration(input)
        if not until:
            raise ValueError("Login cancelled.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                secret = getpass.getpass("SSH password (hidden, blank cancels) > ")
            except getpass.GetPassWarning:
                raise ValueError("Hidden password entry unavailable.") from None
        if not secret:
            raise ValueError("Login cancelled.")
    else:
        _, secret = saved
        until = item.expires

    # Never pass a password in process arguments, environment, scripts or remote bundles.
    with tempfile.TemporaryDirectory(prefix="skill-login-") as tmp:
        directory = Path(tmp).resolve()
        transient = Vault("SSH handoff", str(directory))
        transient.path = directory/"login.cred"
        transient.write(user, secret, until)
        script = directory/"askpass"
        code = "import runpy,sys; sys.exit(runpy.run_path(sys.argv[1])['answer_password'](*sys.argv[2:]))"
        args = [Path(sys.executable).as_posix(), "-I", "-B", "-c", code,
                Path(__file__).resolve().as_posix(), transient.scope, directory.as_posix()]
        script.write_bytes(('#!/bin/sh\nexec '+shlex.join(args)+' "$1"\n').encode())
        script.chmod(0o700)
        def confirmed():
            nonlocal save
            if save:
                item.write(user, secret, until)
                save = False
                print("SSH password saved until", until)
        token = _login.set((str(client), script.as_posix(), confirmed))
        try:
            yield
        finally:
            _login.reset(token)


def password_command(args):
    if not ssh_options():
        return args
    # Explicit direct endpoint only. Ignore proxy, alias and forwarding rules.
    options = ["-oStrictHostKeyChecking=yes","-oPreferredAuthentications=password",
               "-oNumberOfPasswordPrompts=1"]
    if "-F" not in args:
        options = ["-F","none",*options]
    return [args[0],*options,*args[1:]]


def login_run(run, args, target, port="22", *, enabled=True, **kwargs):
    def execute(command,options):
        if kwargs.get("stdout")==subprocess.PIPE or kwargs.get("capture_output"):
            from skill_progress import busy
            with busy("Waiting for SSH response",prompt=not bool(options)):
                return run(command,**options,**kwargs)
        return run(command,**options,**kwargs)
    user, _, host = target.partition("@")
    if not host or not enabled:
        return execute(args,{})
    with ssh_login(host,port,user):
        options = ssh_options()
        command = password_command(args)
        if options and args[0]=="scp":
            ssh = Path(options["executable"])
            options["executable"] = str(ssh.with_name("scp"+ssh.suffix))
            command[1:1] = ["-S",str(ssh)]
        result = execute(command,options)
        if result.returncode==0:
            ssh_verified()
        return result

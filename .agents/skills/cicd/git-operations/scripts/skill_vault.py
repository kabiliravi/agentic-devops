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

    def read(self):
        self.check()
        if not self.path.is_file() or self.path.stat().st_size > 131072:
            raise OSError
        item = json.loads(crypt(self.path.read_bytes(), self.scope, True))
        if not (isinstance(item, list) and len(item) == 2 and all(
                isinstance(value, str) and value and value.isprintable() for value in item)):
            raise ValueError
        return tuple(item)

    def write(self, account, secret):
        if not all(isinstance(v, str) and v and v.isprintable() for v in (account, secret)):
            raise ValueError
        raw = json.dumps([account, secret]).encode()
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

    def choose(self):
        self.mode = "once"
        if not sys.stdin.isatty() or not sys.stdout.isatty() or os.getenv("SKILL_NO_VAULT") == "1":
            return
        try:
            self.check()
            if not self.path.exists():
                self.mode = "offer"
                return
            print(self.purpose, "| U use saved, N replace after verification, O enter once, F forget")
            key = self.ask("Credential [U] > ").strip().upper() or "U"
            if key == "U":
                return self.read()
            if key == "N":
                self.mode = "replace"
            elif key == "F":
                if self.ask("Type FORGET to remove the encrypted local entry > ") == "FORGET":
                    self.path.unlink()
                    print("Saved credential removed. Server credentials are unchanged.")
                    self.mode = "offer"
            elif key != "O":
                print("Using one-time entry.")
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
            self.write(account, secret)
            print("Encrypted credential saved for this OS account.")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if getattr(exc, "winerror", None):
                print("Windows error", exc.winerror, "| Check your Windows user profile and vault folder permissions.")
            print("Credential not saved. Check Windows DPAPI or Linux systemd-creds --user. No plaintext fallback.")

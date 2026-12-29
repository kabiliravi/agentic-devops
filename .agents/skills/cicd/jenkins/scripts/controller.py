# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import base64
import getpass
import http.client
import ipaddress
import json
import re
from terminal import ask as input
import ssl
import sys
import warnings
from session import session
from logbook import event
from terminal import reset, hidden
from urllib.parse import urlsplit, urlencode


class Problem(Exception):
    pass


class ApiError(Problem):
    def __init__(self, status, message):
        self.status = status
        super().__init__(f"HTTP {status}. {message}")


def normalize(raw):
    error = Problem("Enter a full HTTP(S) controller URL with optional port and context path only.")
    if not raw.isascii() or re.search(r"[\s\\@?#%\x00-\x1f\x7f]", raw):
        raise error
    try:
        u = urlsplit(raw)
        host = u.hostname
        port = u.port
    except ValueError:
        raise error from None
    if u.scheme not in ("http", "https") or not host or port == 0 or u.netloc.endswith(":"):
        raise error
    if ":" in host:
        if not re.fullmatch(r"\[[a-fA-F0-9:._]+\](:[0-9]+)?", u.netloc):
            raise error
        ipaddress.IPv6Address(host)
    elif not all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part)
                 for part in host.split(".")):
        raise error
    elif re.fullmatch(r"[0-9.]+", host):
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            raise error from None
    path = u.path.removesuffix("/")
    if any(p in (".", "..") or not re.fullmatch(r"[\w.~-]+", p)
           for p in path.split("/")[1:]):
        raise error
    return f"{u.scheme}://{u.netloc}{path}"


def approved_transport(client):
    return (client.parts.scheme == "https" or
            (client.parts.scheme == "http" and
             (client.parts.hostname in ("127.0.0.1", "::1") or
              getattr(client, "http_opt_in", False) is True)))


class Controller:
    def __init__(self, raw):
        self.url = normalize(raw)
        self.parts = urlsplit(self.url)
        self.auth = None
        self.http_opt_in = False
        self.verbose = False

    def request(self, route, query=None, body=None, mime="application/x-www-form-urlencoded",
                *, method=None, capture=False):
        if getattr(self, "tunnel_process", None) is not None and self.tunnel_process.poll() is not None:
            raise Problem("SSH tunnel closed. Restart repair before continuing.")
        u = self.parts
        factory = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        connection = factory(u.hostname, u.port, timeout=10)
        headers = {"Authorization": self.auth} if self.auth else {}
        if body is not None:
            headers["Content-Type"] = mime
        path = u.path + "/" + route + ("?" + urlencode(query) if query else "")
        try:
            verb = method or ("GET" if body is None else "POST")
            if verb not in ("GET", "HEAD", "OPTIONS"):
                reset()
                session.stage("submitted")
            connection.request(verb, path, body, headers)
            response = connection.getresponse()
            event("HTTP", f"{verb} {response.status}")
            if self.verbose:
                safe = re.fullmatch(r"(?:job/[A-Za-z0-9_.%~-]+/)*(?:api/json|createItem|enable|disable|build|buildWithParameters)", route)
                label = "/" + route if safe else "[endpoint hidden]"
                print(f"[HTTP] {verb} {label} -> {response.status}")
            data = response.read(4_194_305) if (capture or body is None) and 200 <= response.status < 300 else b""
            if len(data) > 4_194_304:
                raise Problem("Response exceeds 4 MiB. Narrow the scope.")
            return response.status, response.headers, data
        except ssl.SSLError:
            raise Problem("TLS failed. Check the hostname and trusted CA chain.") from None
        except (OSError, http.client.HTTPException, UnicodeError):
            raise Problem("Connection failed. Check DNS, port, VPN and timeout.") from None
        finally:
            connection.close()

    def read(self, route, tree, probe=False):
        code, headers, data = self.request(route + "api/json", {"tree": tree})
        if code in (401, 403):
            if probe and not self.auth:
                return None
            raise ApiError(code, "Access denied. Check API token, provider policy and read permissions.")
        if 300 <= code < 400:
            raise Problem("Redirect blocked. Use the canonical API-capable controller URL, not SSO.")
        if code != 200:
            raise ApiError(code, "Check controller readiness and context path." if probe else "Check resource path and permissions.")
        try:
            item = json.loads(data)
        except (ValueError, RecursionError):
            raise Problem("Expected JSON. Check for a proxy or login page.") from None
        if not isinstance(item, dict):
            raise Problem("Unexpected API response.")
        if probe and (not isinstance(item.get("jobs"), list) or
                      not (headers.get("X-Jenkins") or item.get("_class") in
                           ("hudson.model.Hudson", "jenkins.model.Jenkins"))):
            raise Problem("Could not identify a Jenkins controller at this URL.")
        return item

    def health(self):
        return self.read("", "jobs[name]{0,1},quietingDown", probe=True)

    @property
    def allows_token(self):
        return approved_transport(self)

    def token_guide(self):
        print("\nCreate a personal Jenkins API token in your browser")
        if self.parts.scheme == "http" and self.parts.hostname not in ("127.0.0.1", "::1"):
            print("WARNING | Remote HTTP exposes browser passwords, cookies and tokens.")
            print("Use trusted HTTPS or a verified SSH tunnel. On the Jenkins host itself,")
            print("if Jenkins listens on loopback, open the local address below.")
            base = f"http://127.0.0.1:{self.parts.port or 80}{self.parts.path}"
        else:
            base = self.url
        print("1. Sign in to the intended controller with the least-privileged Jenkins account.")
        print("2. Select your profile > Security (older versions: Configure). Shortcut:")
        print("   " + base + "/me/security")
        print("3. Under API Token select Add new Token. Name it for this client, e.g. cli-laptop.")
        print("4. Select Generate. Copy the value immediately into a password manager.")
        print("   It is shown once. Select Done and Save if offered.")
        print("5. Enter the Jenkins user ID here, then paste the token at the hidden prompt.")
        print("   Never paste it into chat, a URL or a shell command. Clear the clipboard.")
        print("6. Check authenticated status, then H for health and F for expected jobs.")
        print("7. Return to Security to revoke the named token after use or exposure.")
        print("   If lost, generate a replacement. Disconnecting does not revoke a token.\n")

    def login(self):
        if not self.allows_token:
            raise Problem("Use HTTPS for remote tokens or an approved local tunnel on numeric loopback.")
        if not sys.stdin.isatty():
            raise Problem("Token entry requires an interactive terminal.")
        print("Verify this trusted API endpoint before sending a token:", self.url)
        from skill_vault import Vault
        vault = Vault("Jenkins API login", self.url, input)
        if self.http_opt_in and self.parts.scheme == "http":
            print("Local encryption protects the saved copy only. HTTP sends your token in cleartext.")
        saved = vault.choose()
        if saved:
            user, token = saved
        else:
            while True:
                user = input("Jenkins user ID (? for token instructions, blank cancels): ").strip()
                if user != "?":
                    break
                self.token_guide()
            if not user or ":" in user:
                raise Problem("Login cancelled or invalid user.")
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                try:
                    token = hidden("API token (hidden): ")
                except getpass.GetPassWarning:
                    raise Problem("Hidden input unavailable.") from None
        if not token:
            raise Problem("Login cancelled.")
        self.auth = "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()
        try:
            if self.read("whoAmI/", "authenticated,name").get("authenticated") is not True:
                raise Problem("Jenkins did not authenticate this session.")
            state = self.health()
            if state is not None:
                vault.verified(user, token)
            return state
        except BaseException:
            self.auth = None
            raise

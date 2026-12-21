# SPDX-License-Identifier: GPL-3.0-or-later
import base64
import getpass
import http.client
import ipaddress
import json
import re
import ssl
import sys
import warnings
from urllib.parse import urlsplit, urlencode


class Problem(Exception):
    pass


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


class Controller:
    def __init__(self, raw):
        self.url = normalize(raw)
        self.parts = urlsplit(self.url)
        self.auth = None

    def request(self, route, query=None, body=None, mime="application/x-www-form-urlencoded"):
        u = self.parts
        factory = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        connection = factory(u.hostname, u.port, timeout=10)
        headers = {"Authorization": self.auth} if self.auth else {}
        if body is not None:
            headers["Content-Type"] = mime
        path = u.path + "/" + route + ("?" + urlencode(query) if query else "")
        try:
            connection.request("GET" if body is None else "POST", path, body, headers)
            response = connection.getresponse()
            data = response.read(4_194_305) if body is None and response.status == 200 else b""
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
            raise Problem("Access denied. Check API token, provider policy and read permissions.")
        if 300 <= code < 400:
            raise Problem("Redirect blocked. Use the canonical API-capable controller URL, not SSO.")
        if code != 200:
            raise Problem(f"HTTP {code}. Check controller readiness and context path.")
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

    def login(self):
        if self.parts.scheme != "https" and self.parts.hostname not in ("127.0.0.1", "::1"):
            raise Problem("Use HTTPS for remote tokens or an approved local tunnel on numeric loopback.")
        if not sys.stdin.isatty():
            raise Problem("Token entry requires an interactive terminal.")
        print("Verify this trusted API endpoint before sending a token:", self.url)
        user = input("Jenkins user (blank cancels): ").strip()
        if not user or ":" in user:
            raise Problem("Login cancelled or invalid user.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                token = getpass.getpass("API token (hidden): ")
            except getpass.GetPassWarning:
                raise Problem("Hidden input unavailable.") from None
        if not token:
            raise Problem("Login cancelled.")
        self.auth = "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()
        try:
            if self.read("whoAmI/", "authenticated,name").get("authenticated") is not True:
                raise Problem("Jenkins did not authenticate this session.")
            return self.health()
        except BaseException:
            self.auth = None
            raise

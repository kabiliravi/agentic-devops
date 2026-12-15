"""Run on a trusted client with existing SSH and database client profiles."""
import http.client
import os
import re
import ssl
import subprocess
import sys
import time
from urllib.parse import urlsplit

from backup_prompts import confirm, enable_editing
import prompt_defaults as hints
from console_ui import say as print, ask as input, activity


def profile(value):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}", value):
        raise ValueError("Use a configured profile name.")
    return value


def ssh_target(value):
    parts = value.split("@")
    if len(parts) > 2 or any(not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,252}", p) for p in parts):
        raise ValueError("Use an SSH alias or user@host.")
    return value


def ssh_options(interactive=False):
    return ["-oBatchMode=" + ("no" if interactive else "yes"), "-oStrictHostKeyChecking=yes",
            "-oNumberOfPasswordPrompts=1", "-oConnectTimeout=8", "-oClearAllForwardings=yes",
            "-oForwardAgent=no", "-oRequestTTY=no"]


def ssh(alias, interactive=False):
    result = subprocess.run(["ssh", "-nT", *ssh_options(interactive), "--", ssh_target(alias),
                             "echo agentic-ready"], capture_output=True, timeout=75 if interactive else 15,
                            env=dict(os.environ, SSH_ASKPASS_REQUIRE="never"))
    return result.returncode == 0 and b"agentic-ready" in result.stdout.splitlines()


def database(kind, name):
    name = profile(name)
    if kind == "pg":
        cmd = ["psql", "-XwAt", "-d", "service=" + name, "-c", "SELECT 1"]
    elif kind == "mysql":
        cmd = ["mysql", "--login-path=" + name, "--batch", "--skip-column-names",
               "--connect-timeout=8", "--execute=SELECT 1"]
    else:
        raise ValueError("Unknown database client.")
    env = os.environ.copy()
    for key in ("PGPASSWORD", "MYSQL_PWD", "PGOPTIONS"):
        env.pop(key, None)
    result = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=15, env=env)
    return result.returncode == 0 and result.stdout.strip() == b"1"


def web(url, marker, webmin=False):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or parsed.query or parsed.fragment or (webmin and parsed.scheme != "https")
            or any(ord(c) < 33 for c in url)):
        raise ValueError("Use a plain endpoint without credentials or query strings.")
    port = parsed.port or (10000 if webmin else None)
    cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    connection = cls(parsed.hostname, port, timeout=10)
    try:
        connection.request("GET", parsed.path or "/", headers={"Accept-Encoding": "identity"})
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise ValueError("HTTP status " + str(response.status))
        return not marker or marker.encode() in response.read(1024 * 1024)
    finally:
        connection.close()


def check(label, probe, *args):
    start = time.monotonic()
    try:
        if probe is ssh:
            ok = probe(*args)
        else:
            with activity("Checking service"):
                ok = probe(*args)
        detail = "" if ok else "unexpected response or authentication failure"
    except FileNotFoundError:
        ok, detail = False, "missing client program"
    except ssl.SSLCertVerificationError:
        ok, detail = False, "certificate verification failed"
    except (TimeoutError, subprocess.TimeoutExpired):
        ok, detail = False, "timeout"
    except ValueError as err:
        ok, detail = False, str(err) if str(err).startswith("HTTP status ") else "invalid input"
    except (OSError, http.client.HTTPException, subprocess.SubprocessError):
        ok, detail = False, "connection or client error"
    print(label, "PASS" if ok else "FAIL", f"{time.monotonic()-start:.2f}s", detail, kind="ok" if ok else "error")
    return ok


def main(progress=None, resume="", interactive=False, install=None, availability=False):
    enable_editing()
    print("Use only approved targets. No passwords, tokens or private URLs containing credentials.")
    print("Use existing trusted client profiles. Empty target skips that category.")
    if not confirm("Type CHECK to run read-only probes from this client: ", "CHECK"):
        return 2
    results = []
    retry = None
    categories = ["SSH", "Webmin", "Application"] if availability else [
        "SSH", "Webmin", "Website", "Database", "Application"]
    if availability:
        print("Guest availability from this workstation. Use the same guest for all three checks.")
        print("Webmin uses HTTPS on port 10000 by default. Enter each hosted app URL separately.")
        print("Use a read-only URL and expected page text. HTTP success alone cannot confirm login.")
    if resume in categories[1:] and confirm(f"Type RESUME to begin at {resume}, Enter to retest all: ", "RESUME"):
        results.extend([None] * categories.index(resume))
        print("Earlier checks count as skipped until retested.")
    for label in categories[len(results):]:
        if progress:
            progress(label)
        if label == "SSH":
            alias = hints.prompt("Guest SSH alias or user@host (verified key)", hints.get("client", "client"), reader=input)
            if alias and install and not install("ssh"):
                results.append(None)
            else:
                results.append(check("SSH", ssh, alias, interactive) if alias else None)
            if results[-1] is True:
                hints.remember("client", client=alias)
            if results[-1] is False:
                retry = label
            continue
        count = 0
        while True:
            prompt = "pg or mysql" if label == "Database" else "full health URL"
            if availability and label == "Webmin":
                prompt = "HTTPS URL (https://guest.example:10000/)"
            value = input(f"{label} {prompt} (Enter to finish): ").strip()
            if not value:
                break
            count += 1
            name = f"{label} #{count}"
            if label == "Database":
                tool = {"pg": "psql", "mysql": "mysql"}.get(value)
                if tool and install and not install(tool):
                    results.append(None)
                    continue
                result = check(name, database, value, input("Existing client profile name: ").strip())
            else:
                marker = input("Expected public text in response (Enter for HTTP status only): ")
                result = check(name, web, value, marker, label == "Webmin")
                if not marker:
                    print("HTTP status only. Login and business functions remain untested.")
            if not result and retry is None:
                retry = label
            results.append(result)
            if label == "Webmin":
                break
        if not count:
            results.append(None)
    if availability:
        print("These probes cannot establish VM ownership or authorize a restart.")
    if progress and retry:
        progress(retry)
    if False in results:
        print("Next: recheck failed profiles, service logs and guest listeners. Rerun this client check.")
    elif None in results:
        print("Next: review skipped categories and run the complete client check when ready.")
    else:
        print("Selected checks passed. Verify application data and any authenticated business workflow.")
    print("Passed", results.count(True), "failed", results.count(False), "skipped", results.count(None))
    return 1 if False in results else 2 if None in results else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("Checks cancelled.")

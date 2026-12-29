# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Review Git credential references without running Pipeline source or reading secrets."""
import re
from urllib.parse import urlsplit

import checkout_review as checkout
from controller import Problem
import scm
from terminal import ask


def references(report):
    pairs = report.checkout.requests | report.remotes
    for _, text, _ in report.groovy:
        for key, url in checkout.matches(text):
            pairs.add((key[3], checkout.repository(url[3])))
        # Only parse simple literal entries inside userRemoteConfigs lists.
        masked = checkout.TOKEN.sub(lambda m: " " * len(m[0]), text)
        for group in re.finditer(r"\buserRemoteConfigs\s*:\s*\[", masked):
            pos = group.end()
            while True:
                entry = re.compile(r"\s*\[([^\[\]]*)\]\s*,?").match(masked, pos)
                if not entry:
                    break
                args = text[entry.start(1):entry.end(1)]
                for key, url in checkout.matches("git " + args.strip()):
                    pairs.add((key[3], checkout.repository(url[3])))
                pos = entry.end()
    return {(key, repo) for key, repo in pairs if repo and re.fullmatch(checkout.ID, key)}


def parent(path):
    # Each Jenkins path component is job/<encoded name>/, including names like "job".
    return path.rstrip("/").rsplit("/", 2)[0] + "/" if path.count("/") > 2 else ""


def inspect_ids(c, folder):
    ids = set()
    while True:
        domain = folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
        ids.update(scm.ids(c, domain))
        if not folder:
            return ids
        folder = parent(folder)


def repair(c, path, report, menu):
    try:
        return review(c, path, report, menu)
    except Problem as exc:
        print("Git credential check incomplete |", exc)
        print("Check permissions and credential scope before retrying. No build was submitted.")


def review(c, path, report, menu):
    if not c.auth or not c.allows_token:
        raise Problem("Sign in to the trusted Jenkins controller first.")
    if not re.fullmatch(r"(?:job/[A-Za-z0-9_](?:[A-Za-z0-9_.-]|%20)*/)+", path):
        raise Problem("Select a Jenkins job or folder/job first.")
    folder = parent(path)
    pairs = references(report)
    if report.checkout.replacement():
        print("Earlier checkout succeeded with", report.checkout.replacement(),
              "| Prefer reusing it if the intended repository and permissions match.")
    if not pairs:
        print("No literal Git credential and URL pair. Scan the Jenkinsfile with S or W.")
        return
    known = inspect_ids(c, folder)
    choices = []
    print("Check the trusted Jenkinsfile revision and repository before granting access.")
    print("Inventory covers visible default domains only. Check custom domains and inherited access.")
    for key, repo in sorted(pairs):
        protocol = "SSH" if repo.startswith("ssh://") else "HTTPS"
        print(protocol, repo, "| credentialsId", key)
        if key in known:
            print("Present. Check type, folder visibility and repository permissions. No overwrite.")
        elif any(other == key and url != repo for other, url in pairs):
            print("Multiple destinations for one ID. Review the Jenkinsfile before provisioning.")
        elif (key, repo) in report.checkout.requests and report.checkout.ambiguous:
            print("Ambiguous build output. Review the source and individual checkout failures.")
        else:
            choices.append((key, repo))
            print("Missing from visible stores |", len(choices))
    if not choices:
        return
    if len(choices) == 1:
        key, repo = choices[0]
    else:
        number = ask("Missing credential number (Enter cancels) > ").strip()
        if not re.fullmatch(r"[1-9][0-9]{0,4}", number) or int(number) > len(choices):
            return
        key, repo = choices[int(number)-1]
    print("Target", c.url, "| scope", folder or "controller-wide", "|", repo, "| ID", key)
    if report.checkout.missing == key and report.checkout.replacement():
        print("Alternative: reuse", report.checkout.replacement(), "in the Jenkinsfile. S scans local source for a draft.")
    if repo.startswith("https://"):
        if menu("HTTPS checkout", {"H": "Create username and token credential " + key, "0": "Cancel"}) != "H":
            return
        print("Use a clean clone URL without embedded login names. Private Git checkout needs a provider token.")
        scm.store_credential(c, folder, repo + ".git", key)
    else:
        if urlsplit(repo).netloc not in ("git@bitbucket.org", "git@ssh.bitbucket.org"):
            print("Use Git access > U or M to provision an SSH Username with private key for git using ID", key)
            return
        if menu("SSH checkout", {"B": "Generate or reuse Bitbucket deploy key " + key, "0": "Cancel"}) != "B":
            return
        from bitbucket_link import link
        if not link(c, repo + ".git", folder, credential_id=key):
            print("Automatic registration not confirmed. Check manual registration before building.")
            return
        if key not in inspect_ids(c, folder):
            print("SSH credential unverified. Check registration and the Jenkins store.")
            return
        print("SSH credential ID visible. Confirm the public key is registered for this repository.")
    print("Review the checkout URL and start a new build when ready. No job or source changes made.")


def check_bindings(c, path, report):
    """Compare literal binding hints with accessible IDs. Never reuse SCM secrets."""
    from credential_manager import KINDS, references as bindings
    hints = bindings(report)
    for key in sorted(report.bindings):
        print("Pipeline credential", key)
        found = {KINDS[kind][0] for kind in hints.get(key, set())}
        if found:
            print("Possible binding type from source |", ", ".join(sorted(found)))
        else:
            print("Type unknown. Use W or S to inspect the matching Jenkinsfile revision and withCredentials block.")
    print("Verify the deployment target and binding before changing anything. Do not substitute a Git login.")
    if not c.auth or not c.allows_token:
        print("Connect securely to Jenkins to inspect credential IDs.")
        return
    try:
        visible = inspect_ids(c, parent(path))
    except Problem:
        print("Cannot verify IDs. Check Credentials/View and folder access.")
        return
    for key in sorted(report.bindings):
        if key in visible:
            print(key, "visible to API user. Check job access, domain and matching credential kind.")
        else:
            print(key, "not visible in checked default domains. Check restricted domains and permissions first.")
            print("If absent, use folder Credentials or Manage Jenkins > Credentials > Add Credentials.")
            print("Use the exact ID and the approved environment secret of the required kind. Recheck with B.")
    print("No credentials changed. Passing the ID check does not verify deployment access.")


def verify_advertisement(response):
    """Read only Git protocol framing and the first advertised ref or capabilities."""
    def packet():
        header = response.read(4)
        if not re.fullmatch(rb"[0-9a-fA-F]{4}",header):
            raise Problem("HTTP 200 | Invalid Git packet header. Check proxies. Token status unknown.")
        size = int(header,16)
        if size==0:
            return None
        if not 4 <= size <= 65520:
            raise Problem("HTTP 200 | Invalid Git packet length. Token status unknown.")
        data = response.read(size-4)
        if len(data)!=size-4:
            raise Problem("HTTP 200 | Truncated Git packet. Retry the read check.")
        if data.startswith(b"ERR "):
            raise Problem("Git returned an error inside HTTP 200. Check repository access and service status.")
        return data.rstrip(b"\r\n")

    first = packet()
    if first==b"# service=git-upload-pack":
        if packet() is not None:
            raise Problem("HTTP 200 | Git service header missing flush packet. Token status unknown.")
        first = packet()
    if first==b"version 2":
        for _ in range(32):
            feature = packet()
            if feature is None:
                break
            if feature.split(b"=",1)[0]==b"ls-refs":
                return "Git service advertised reference discovery (v2)"
    elif first==b"version 1":
        first = packet()
    if first and re.match(rb"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64}) (?:HEAD|refs/[^\x00\s]+|capabilities\^\{\})(?:\x00|$)",first):
        return "Git repository advertised references"
    raise Problem("HTTP 200 | No recognizable Git references. Empty repository or unexpected response. Token status unknown.")


def bitbucket_read(repo,username,token):
    """One HTTPS request to the fixed Bitbucket host. No redirects or Git credential helper."""
    import base64
    import http.client
    if not re.fullmatch(r"https://bitbucket\.org/[\w.-]+/[\w.-]+",repo,re.ASCII) or checkout.repository(repo)!=repo:
        raise Problem("Expected a clean Bitbucket Cloud repository URL.")
    connection=http.client.HTTPSConnection("bitbucket.org",timeout=15)
    try:
        auth=base64.b64encode((username+":"+token).encode()).decode()
        connection.request("GET",urlsplit(repo).path+".git/info/refs?service=git-upload-pack",
                           headers={"Authorization":"Basic "+auth})
        response=connection.getresponse()
        if response.status!=200:
            raise Problem(f"HTTP {response.status}. Check repository visibility, token type, expiry and read access.")
        if response.getheader("Content-Type","").split(";")[0].strip().lower()!="application/x-git-upload-pack-advertisement":
            raise Problem("Expected Git data. Check the repository URL or proxy.")
        if response.getheader("Content-Encoding","identity").lower()!="identity":
            raise Problem("HTTP 200 | Encoded Git response. Check proxy settings. Token status unknown.")
        return verify_advertisement(response)
    except (OSError,http.client.HTTPException):
        raise Problem("Bitbucket connection failed. Check DNS, network and TLS.") from None
    finally:
        connection.close()


def initial_checkout(report,menu):
    import sys
    from terminal import hidden
    ev=report.checkout
    key=ev.selected_id or ev.missing
    if not key or not ev.repo:
        return False
    matched=(key,ev.repo) in report.remotes
    print("Job configuration matches this failed fetch." if matched else
          "Current job configuration unavailable or different. Check Configure > Pipeline > SCM before making changes.")
    print("In Jenkins check Username with password for",key,"in the job folder or inherited store.")
    print("Check other jobs using this ID before rotation. A separate credential ID limits changes to this job.")
    if not re.fullmatch(r"https://bitbucket\.org/[\w.-]+/[\w.-]+",ev.repo,re.ASCII):
        return False
    print("Bitbucket Git read check from this computer. No changes to Jenkins or Bitbucket.")
    print("Use a Bitbucket API token with read:repository:bitbucket or a repository access token with Read.")
    print("https://id.atlassian.com/manage-profile/security/api-tokens")
    while True:
        pick=menu("Jenkinsfile access | "+ev.repo+" | "+key,{
            "T":"Check a Bitbucket API token for Git read access",
            "R":"Check a repository access token for Git read access",
            "H":"Show how to correct the Jenkins job credential",
            "D":"Continue to other diagnostics","0":"Back"})
        if pick=="0":
            return True
        if pick=="D":
            return False
        if pick=="H":
            print("Open Jenkins over HTTPS or a verified SSH tunnel. Configure > Pipeline > SCM > Git.")
            print("Check the URL and selected credential",key,"against the intended repository.")
            print("Add or update Username with password. API token username x-bitbucket-api-token-auth, repository token username x-token-auth.")
            print("Enter the Bitbucket token as password. Save the job after selecting the correct ID.")
            print("Verify with a checkout-only job before allowing any deployment.")
            ask("Enter to return > ")
            continue
        if not sys.stdin.isatty():
            raise Problem("Use an interactive terminal for hidden token input.")
        username="x-bitbucket-api-token-auth" if pick=="T" else "x-token-auth"
        print("Confirm the intended repository",ev.repo,"| Git username",username)
        if ask("Send one read request to bitbucket.org? [y/N] > ").lower()!="y":
            continue
        token=hidden("Bitbucket token only (hidden, Enter cancels) > ")
        if not token:
            continue
        try:
            result=bitbucket_read(ev.repo,username,token)
            print("PASS |",result,"from this computer. Jenkins credentials were not tested or modified.")
            print("Next choose H to review the job SCM credential",key)
        except Problem as exc:
            print("Read unverified |",exc)
        finally:
            del token
        ask("Enter to return > ")

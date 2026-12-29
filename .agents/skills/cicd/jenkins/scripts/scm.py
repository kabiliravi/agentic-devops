# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Build a disabled Pipeline from SCM without fetching or running repository code."""
import getpass
import re
from terminal import ask as input
import sys
import warnings
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit

from controller import Problem, normalize
from session import session
from terminal import hidden
from git_access import choose_ssh, guide, ssh_url


def relative(value):
    if (not value or value.startswith("-") or "\\" in value
            or any(part in ("", ".", "..", ".git") for part in value.split("/"))
            or any(not ch.isprintable() for ch in value)):
        raise Problem("Expected a repository-relative path without traversal.")
    return value


def parse_source(url):
    if url.startswith(("git@", "ssh://")):
        return ssh_url(url), "main", "Jenkinsfile"
    if re.search(r"[\s\\?#@]", url) or not url.lower().startswith("https://"):
        raise Problem("Use a clean HTTPS Git clone or file URL without credentials, query or fragment.")
    u = urlsplit(url)
    base = normalize("https://" + u.netloc)
    parts = u.path.strip("/").split("/")
    marker = None
    if u.hostname == "bitbucket.org" and parts[2:3] == ["src"]:
        marker = 3
    elif parts[2:3] == ["blob"]:
        marker = 3
    elif "-" in parts[2:] and parts[parts.index("-", 2)+1:parts.index("-", 2)+2] == ["blob"]:
        marker = parts.index("-", 2) + 2
    branch, script = "main", "Jenkinsfile"
    if marker:
        if len(parts) < marker + 2:
            raise Problem("A file URL must include both the branch and Jenkinsfile path.")
        branch = unquote(parts[marker], errors="strict")
        script = unquote("/".join(parts[marker+1:]), errors="strict")
        parts = parts[:2] if marker == 3 else parts[:marker - 2]
    if not parts or any(not re.fullmatch(r"[A-Za-z0-9_~.-]+", p) or p in (".", "..") for p in parts):
        raise Problem("Use the clean HTTPS clone URL from the repository Clone menu.")
    repo = base + "/" + "/".join(parts)
    if marker and not repo.endswith(".git"):
        repo += ".git"
    return repo, relative(branch), relative(script)


def ids(c, domain):
    entries = c.read(domain, "credentials[id]").get("credentials")
    if not isinstance(entries, list):
        raise Problem("Cannot verify Jenkins credential IDs. Check Credentials/View.")
    if any(not isinstance(item, dict) or not isinstance(item.get("id"), str) for item in entries):
        raise Problem("Incomplete credential inventory. Verify Credentials/View.")
    return {item["id"] for item in entries}


def store_credential(c, folder, repo, key, *, check_read=False):
    domain = folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
    if key in ids(c, domain):
        raise Problem("Credential ID already exists. Choose existing ID or a unique new ID.")
    if not sys.stdin.isatty():
        raise Problem("Use an interactive terminal for the Git token.")
    scope = ""
    if urlsplit(repo).hostname == "bitbucket.org":
        from menus import menu
        print("Use an existing Bitbucket token. Only the Jenkins credential will be created.")
        kind = menu("Bitbucket token", {
            "1": "Repository settings > Access tokens",
            "2": "Atlassian account > Security > API tokens",
            "3": "Project settings > Access tokens",
            "4": "Workspace settings > Access tokens",
            "0": "Cancel"})
        scope = {"1":"Repository","2":"Account","3":"Project","4":"Workspace"}.get(kind)
        if not scope:
            raise Problem("No token type selected. Nothing stored.")
        username = "x-bitbucket-api-token-auth" if kind == "2" else "x-token-auth"
        print("Bitbucket",scope,"token | Jenkins ID",key,"|",repo)
        if kind in ("3","4"):
            print("Verify this repository belongs to the selected",scope.lower(),
                  "and the token has repository Read. Other repositories may also be accessible.")
        if kind == "2":
            print("Create a scoped Bitbucket API token with read:repository:bitbucket at")
            print("https://id.atlassian.com/manage-profile/security/api-tokens")
        print("Git username", username, "| check repository read access and expiry.")
        print("Paste the secret value at the hidden prompt. The token name alone cannot authenticate.")
    else:
        username = input("Git username: ").strip()
    if not username or ":" in username or not username.isprintable():
        raise Problem("Invalid Git username.")
    print("Destination", c.url + "/" + domain, "| ID", key)
    print("Accessible to jobs in", "this folder and descendants" if folder else "the entire controller")
    print("Use a dedicated read-only Git token. Storage persists even if job creation fails.")
    print("Review trust and permissions. Removing a shared credential may break other jobs.")
    if c.http_opt_in:
        print("WARNING | Remote HTTP exposes this Git token too. Prefer HTTPS or a verified SSH tunnel.")
    if input(f"Type STORE {key} to save this credential in Jenkins: ", completion="STORE " + key) != "STORE " + key:
        raise Problem("Credential creation cancelled.")
    from skill_vault import Vault
    context = [c.url, domain, repo, username]
    if scope:
        context.extend([scope, key])
    vault = Vault("Git checkout token", context, input)
    saved = vault.choose() if scope or not c.http_opt_in else None
    if saved:
        _, token = saved
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                token = hidden("Git access token (hidden, separate from Jenkins API token): ")
            except getpass.GetPassWarning:
                raise Problem("Hidden input unavailable.") from None
    if not token or not token.isprintable():
        raise Problem("Missing or invalid Git token.")
    if check_read:
        from credential_repair import bitbucket_read
        print("Read check |",bitbucket_read(repo.removesuffix(".git"),username,token))
    purpose = f"Bitbucket {scope} token" if scope else "Git"
    root = ET.Element("com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl")
    for tag, value in (("scope", "GLOBAL"), ("id", key), ("description", f"HTTPS Git checkout | {purpose} | {urlsplit(repo).hostname}{urlsplit(repo).path.removesuffix('.git')} | {key}"),
                       ("username", username), ("password", token)):
        ET.SubElement(root, tag).text = value
    print("Submitting once. If interrupted, check the credential ID in Jenkins before retrying.")
    code, _, _ = c.request(domain + "createCredentials", body=ET.tostring(root, encoding="utf-8"),
                           mime="application/xml")
    if code not in (200, 201, 204, 302, 303) or key not in ids(c, domain):
        raise Problem(f"HTTP {code}. Credential unverified. Inspect the store before retrying.")
    print("Verified credential ID", key, "| repository access still requires checkout verification.")
    vault.verified(username, token)


def scm_pipeline(c, folder, url, menu):
    repo, branch, script = parse_source(url)
    session.remember("source", url)
    print("Repository", repo)
    print("For branches containing /, check both defaults and correct the split if needed.")
    branch = relative(session.ask("branch", "Branch", branch))
    if (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", branch)
            or ".." in branch or branch.endswith(".") or any(
                p.startswith(".") or p.endswith(".lock") for p in branch.split("/"))):
        raise Problem("Enter a literal branch name without wildcards.")
    session.remember("branch", branch)
    script = relative(session.ask("script", "Jenkinsfile path", script))
    session.remember("script", script)
    print("Review Git source |", repo, "| branch", branch, "| file", script)
    print("Only use trusted repositories. Branch changes can change what future builds execute.")
    while True:
        choices = {} if repo.startswith("ssh://") else {
            "1": "HTTPS - public repository",
            "2": "HTTPS - existing Jenkins username/password credential ID",
            "3": "HTTPS - save Git username + provider access token in Jenkins"}
        choices.update({"4": "SSH - use Jenkins SSH private key credential ID",
                        "G": "Set up credentials | manual, Windows or Unix host key generation",
                        "0": "Cancel"})
        if urlsplit(repo).hostname in ("bitbucket.org", "ssh.bitbucket.org"):
            choices["B"] = "SSH to Jenkins and link Bitbucket repository key"
        mode = menu("Git checkout authentication", choices)
        if mode != "G":
            break
        guide(menu, c)
    if mode == "4":
        repo = choose_ssh(repo)
        print("Checkout", repo, "| use an SSH Username with private key credential for git.")
        print("Check repository access and Git host key verification before enabling.")
    if mode == "0":
        raise Problem("Cancelled.")
    key = ""
    if mode == "B":
        from bitbucket_link import link
        linked = link(c, repo, folder)
        if not linked:
            raise Problem("Key registration incomplete. Pipeline creation stopped.")
        repo, key = linked
        session.stage("draft")
    elif mode != "1":
        key = input("Jenkins credential ID (not a secret): ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", key):
            raise Problem("Use a simple credential ID.")
        print("Verify this ID is intended for", urlsplit(repo).hostname, "and this repository.")
        if mode == "3":
            store_credential(c, folder, repo, key)
            # A verified credential persists independently of the job. Resume by ID.
            session.remember("checkout", "2")
            session.stage("draft")
        elif mode != "4":
            print("Existing ID must be a username/password credential visible to this job.")
    job = ET.Element("flow-definition", plugin="workflow-job")
    ET.SubElement(job, "properties")
    definition = ET.SubElement(job, "definition", {
        "class": "org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition", "plugin": "workflow-cps"})
    scm = ET.SubElement(definition, "scm", {"class": "hudson.plugins.git.GitSCM", "plugin": "git"})
    ET.SubElement(scm, "configVersion").text = "2"
    remote = ET.SubElement(ET.SubElement(scm, "userRemoteConfigs"), "hudson.plugins.git.UserRemoteConfig")
    ET.SubElement(remote, "url").text = repo
    if key:
        ET.SubElement(remote, "credentialsId").text = key
    spec = ET.SubElement(ET.SubElement(scm, "branches"), "hudson.plugins.git.BranchSpec")
    ET.SubElement(spec, "name").text = "*/" + branch
    ET.SubElement(scm, "extensions")
    ET.SubElement(definition, "scriptPath").text = script
    ET.SubElement(definition, "lightweight").text = "false"
    ET.SubElement(job, "triggers")
    ET.SubElement(job, "disabled").text = "true"
    print("Git checkout has not been tested. Verify the SCM configuration before enabling.")
    return ET.tostring(job, encoding="utf-8", xml_declaration=True)

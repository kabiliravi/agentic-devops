# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Bitbucket Cloud repository deploy keys. No redirects or arbitrary API origins."""
import base64
import hashlib
import http.client
import json
import re
import sys
from urllib.parse import urlsplit


class KeyProblem(Exception):
    pass


class UploadRejected(KeyProblem):
    pass


def rejection_reason(raw):
    # Never echo remote messages, which may contain sensitive values.
    try:
        error = json.loads(raw).get("error", {})
        fields = error.get("fields", {})
        detail = (str(error.get("message", "")) + " " + str(fields)).casefold()
    except (AttributeError, ValueError, RecursionError):
        fields, detail = {}, ""
    if isinstance(fields, dict) and "label" in fields:
        return "Label rejected. Compare repository access key labels."
    if any(word in detail for word in ("already", "unique", "duplicate", "in use")):
        return ("Possible duplicate key. Compare the fingerprint with personal, workspace, project and "
                "repository keys. If assigned to a personal account or workspace, use a new dedicated "
                "Jenkins credential ID and key. Keep the existing key intact.")
    if (isinstance(fields, dict) and "key" in fields) or "invalid key" in detail:
        return "Public key rejected. Check the Ed25519 format and workspace key restrictions."
    return "Validation failed. Compare the fingerprint and label in Repository settings > Access keys."


def repository(value):
    value = re.sub(r"^(?:https://bitbucket\.org/|ssh://git@(?:ssh\.)?bitbucket\.org/|git@(?:ssh\.)?bitbucket\.org:)", "", value)
    value = value.rstrip("/").removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,149}", value):
        raise KeyProblem("Enter workspace/repository or a clean Bitbucket Cloud clone URL.")
    return value


def label_for(ui):
    label = ui.ask("SSH label and Jenkins credential ID", default=ui.data.get("label", "jenkins-creds"))
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", label):
        raise KeyProblem("Use a simple credential ID with letters, digits, dots, underscores or hyphens.")
    ui.remember("label", label)
    return label


def fingerprint(public):
    parts = public.split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519" or len(parts[1]) > 150:
        raise KeyProblem("Expected an OpenSSH Ed25519 public key.")
    try:
        data = base64.b64decode(parts[1], validate=True)
    except ValueError:
        raise KeyProblem("Invalid public key encoding.") from None
    if len(data) != 51 or not data.startswith(b"\0\0\0\x0bssh-ed25519\0\0\0\x20"):
        raise KeyProblem("Invalid Ed25519 public key.")
    return "SHA256:" + base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")


class Cloud:
    def __init__(self, repo, email, token):
        self.pending_save = None
        self.repo = repository(repo)
        self.path = "/2.0/repositories/" + self.repo + "/deploy-keys"
        if not re.fullmatch(r"[^:@\s]+@[^:@\s]+", email) or not token or not token.isprintable():
            raise KeyProblem("Atlassian email and Bitbucket API token required.")
        self.auth = "Basic " + base64.b64encode((email + ":" + token).encode()).decode()

    def request(self, path, payload=None):
        headers = {"Authorization": self.auth, "Accept": "application/json"}
        body = None
        if payload:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        client = http.client.HTTPSConnection("api.bitbucket.org", timeout=20)
        try:
            client.request("POST" if payload else "GET", path, body, headers)
            response = client.getresponse()
            if payload and response.status in (400, 409, 422):
                raise UploadRejected(f"Bitbucket HTTP {response.status}. " + rejection_reason(response.read(65536)))
            if response.status not in (200, 201):
                raise KeyProblem(f"Bitbucket HTTP {response.status}. Check repository, API scopes, duplicate keys and rate limits.")
            raw = response.read(1048577)
            if len(raw) > 1048576:
                raise KeyProblem("Bitbucket response too large.")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise KeyProblem("Unexpected Bitbucket response.")
            return result
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            raise KeyProblem("Bitbucket connection or response failed. Recheck keys before retrying.") from None
        finally:
            client.close()

    def keys(self):
        path = self.path
        rows = []
        for _ in range(50):
            page = self.request(path)
            values = page.get("values")
            if not isinstance(values, list) or any(not isinstance(row, dict) or
                    not isinstance(row.get("key"), str) or not isinstance(row.get("label"), str) for row in values):
                raise KeyProblem("Repository key inventory unavailable.")
            rows.extend(values)
            if not page.get("next"):
                if self.pending_save:
                    vault, email, token = self.pending_save
                    self.pending_save = None
                    vault.verified(email, token)
                return rows
            link = urlsplit(page["next"])
            if (link.scheme, link.netloc, link.path) != ("https", "api.bitbucket.org", self.path):
                raise KeyProblem("Unexpected pagination destination.")
            path = self.path + "?" + link.query
        raise KeyProblem("Incomplete key inventory. No changes made.")


def login(ui, repo=""):
    if not sys.stdin.isatty():
        raise KeyProblem("Use an interactive terminal for token input.")
    if not repo:
        repo = ui.ask("Bitbucket workspace/repository", default=ui.data.get("repository", ""))
    repo = repository(repo)
    ui.remember("repository", repo)
    print("Bitbucket Cloud |", repo, "| Repository settings > Access keys")
    print("Use a scoped Bitbucket API token with admin:repository:bitbucket and write:ssh-key:bitbucket.")
    from skill_vault import Vault
    vault = Vault("Bitbucket API login", "https://api.bitbucket.org/" + repo, ui.ask)
    email, token = vault.choose() or (
        ui.ask("Atlassian account email"), ui.ask("Bitbucket API token (hidden)", secret=True))
    client = Cloud(repo, email, token)
    client.pending_save = (vault, email, token)
    return client


def registered(rows, label, public):
    for row in rows:
        if row["key"].split()[:2] == public.split()[:2]:
            if row["label"] != label:
                print("Same key registered under another Bitbucket label. Jenkins credential ID stays unchanged.")
            return True
    if any(row["label"] == label for row in rows):
        raise KeyProblem("Label already belongs to a different public key. No overwrite.")
    return False


def publish(ui, cloud, label, public):
    mark = fingerprint(public)
    if registered(cloud.keys(), label, public):
        print("Matching Bitbucket key already verified.", mark)
        ui.remember("pending", "")
        return True
    print("Read-only repository access:", cloud.repo, "| Label:", label, "|", mark)
    print("Anyone with the private key can clone this repository. Revoking the key stops new checkouts.")
    if ui.ask("Type ADD " + cloud.repo + " to publish the public key") != "ADD " + cloud.repo:
        print("Upload cancelled.")
        return False
    ui.remember("pending", "bitbucket")
    ui.event("bitbucket_pending")
    try:
        cloud.request(cloud.path, {"label": label, "key": " ".join(public.split()[:2]) + " " + label})
    except UploadRejected as rejection:
        ui.remember("pending", "")
        try:
            found = registered(cloud.keys(), label, public)
        except KeyProblem as exc:
            raise UploadRejected(f"{rejection} Recheck failed. {exc}") from None
        if not found:
            raise
    else:
        found = registered(cloud.keys(), label, public)
    if not found:
        raise KeyProblem("Upload unverified. Recheck the repository before retrying.")
    ui.remember("pending", "")
    ui.event("bitbucket_verified")
    print("Verified Bitbucket repository key", mark)
    return True

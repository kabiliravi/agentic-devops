# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Job-scoped Jenkins credential provisioning. No build or deployment operations."""
import base64
import getpass
from pathlib import Path
import re
import warnings
import xml.etree.ElementTree as ET

import checkout_review
from controller import Problem
from credential_repair import parent, inspect_ids
from terminal import ask, hidden

KINDS = {
    "file": ("Secret file", "org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl"),
    "string": ("Secret text", "org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl"),
    "usernamePassword": ("Username with password", "com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl"),
    "sshUserPrivateKey": ("SSH username with private key", "com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey"),
}


def references(report):
    """Only infer types from literal calls. Never execute Pipeline source."""
    result = {key:set() for key in report.bindings if re.fullmatch(checkout_review.ID, key)}
    for _, source, _ in report.groovy:
        masked = checkout_review.TOKEN.sub(lambda m: " "*len(m[0]), source)
        for match in re.finditer(r"\b(file|string|usernamePassword|sshUserPrivateKey|credentials)\s*\(([^()]{0,4096})\)", masked):
            args = source[slice(*match.span(2))]
            args = checkout_review.TOKEN.sub(lambda m: " "*len(m[0]) if m[0].startswith("/") else m[0], args)
            if match[1] == "credentials":
                value = re.fullmatch(r"""\s*(['"])([\w.-]+)\1\s*""", args)
                if value and re.fullmatch(checkout_review.ID, value[2]):
                    result.setdefault(value[2],set())
                continue
            for field in checkout_review.ARG.finditer(args):
                if (field[1]=="credentialsId" and re.fullmatch(checkout_review.ID, field[3])
                        and match[2][field.start():].startswith("credentialsId")
                        and (not args[field.end():].strip() or args[field.end():].lstrip().startswith(","))):
                    result.setdefault(field[3],set()).add(match[1])
    return result


def secure(c):
    from controller import approved_transport
    if not c.auth or not approved_transport(c):
        raise Problem("Sign in with HTTPS, a verified tunnel or explicitly accepted HTTP.")


def validate(folder, key):
    if not re.fullmatch(r"(?:job/(?:[A-Za-z0-9_-]|%20)(?:[A-Za-z0-9_.-]|%20)*/)*",folder):
        raise Problem("Invalid Jenkins folder path.")
    if not re.fullmatch(checkout_review.ID,key):
        raise Problem("Invalid credential ID.")


def secret(label):
    with warnings.catch_warnings():
        warnings.simplefilter("error",getpass.GetPassWarning)
        try:
            value = hidden(label+" (hidden, blank cancels) > ")
        except getpass.GetPassWarning:
            raise Problem("Hidden input unavailable.") from None
    if not value or not value.isprintable():
        raise Problem("Cancelled or unsupported input.")
    return value


def payload(kind, key, description, *, data=None, filename="deploy_key", username=None):
    root = ET.Element(KINDS[kind][1])
    for tag, value in (("scope","GLOBAL"),("id",key),("description",description)):
        ET.SubElement(root,tag).text = value
    if kind=="file":
        if not data or len(data)>1048576:
            raise Problem("Expected a nonempty file up to 1 MiB.")
        ET.SubElement(root,"fileName").text = filename
        ET.SubElement(root,"secretBytes").text = base64.b64encode(data).decode()
    elif kind=="string":
        ET.SubElement(root,"secret").text = secret("Secret text")
    else:
        ET.SubElement(root,"username").text = username or secret("Username")
        if kind=="usernamePassword":
            ET.SubElement(root,"password").text = secret("Password or access token")
        else:
            from deployment import identity
            if data is None:
                private, _, fingerprint = identity(select_file())
                print("SSH fingerprint", fingerprint)
            else:
                if not username or not data:
                    raise Problem("Expected a tested SSH login and key.")
                private = data
            source = ET.SubElement(root,"privateKeySource",{"class":root.tag+"$DirectEntryPrivateKeySource"})
            ET.SubElement(source,"privateKey").text = private.decode("ascii")
    return root


def select_file():
    path = Path(ask("Absolute local file path (outside Git, Enter cancels) > ").strip('"')).expanduser()
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or any((p/".git").exists() for p in path.resolve().parents)
            or not re.fullmatch(r"[\w.-]{1,160}",path.name) or path.stat().st_size>1048576):
        raise Problem("Select a regular file outside Git up to 1 MiB.")
    return path


def create(c, folder, key, kind, description, confirm, *, data=None, lookup=None, username=None):
    secure(c)
    validate(folder,key)
    lookup = lookup or inspect_ids
    if key in lookup(c,folder):
        raise Problem("Credential ID visible here or inherited. No overwrite. Check scope and type.")
    domain = folder+"credentials/store/"+("folder" if folder else "system")+"/domain/_/"
    print("Create",KINDS[kind][0],key,"on",c.url,"|",folder or "controller-wide")
    print("Jobs in scope can use this credential. Verify trusted jobs, environment and restricted domains.")
    filename = "deploy_key"
    if kind=="file" and data is None:
        path = select_file()
        filename, data = path.name, path.read_bytes()
    root = payload(kind,key,description,data=data,filename=filename,username=username)
    confirm("STORE",key+" IN "+(folder or "controller-wide"))
    if key in lookup(c,folder):
        raise Problem("ID appeared during review. No changes submitted.")
    code, _, _ = c.request(domain+"createCredentials",body=ET.tostring(root,encoding="utf-8"),mime="application/xml")
    if code not in (200,201,204,302,303):
        raise Problem(f"HTTP {code}. Check credential permissions and plugins. Inspect the store before retrying.")
    rows = c.read(domain,"credentials[id,_class,description]").get("credentials") or []
    if not any(isinstance(row,dict) and row.get("id")==key and row.get("_class")==root.tag
               and row.get("description")==description for row in rows):
        raise Problem("Write unverified. Check ID, kind and description before retrying.")
    print("Verified credential metadata only. No job submitted, tested or deployed.")


def manage(c,path,report,menu):
    from deployment import SSH_KINDS, confirm, discover, wizard
    secure(c)
    if not path.startswith("job/") or not path.endswith("/"):
        raise Problem("Select a job first.")
    validate(path,"check")
    folder = parent(path)
    print("Provisioning only |",c.url,path,"|",report.status)
    for finding in report.findings:
        print(finding)
    print("Keep deployment blocked until the test gate is verified. No automatic retry.")
    refs = references(report)
    if not refs:
        print("No literal bindings. Choose W or S for Pipeline source or inspect the exact failed build.")
        return
    known = inspect_ids(c,folder)
    keys = sorted(refs,key=lambda k:(k not in report.bindings,k))
    for i,key in enumerate(keys,1):
        print(i,key,"|",", ".join(KINDS[t][0] for t in sorted(refs[key])) or "type unknown",
              "|", "visible" if key in known else "not visible in default domains",
              "|", "failed binding" if key in report.bindings else "source reference")
    choice = ask("Select number or credential ID (Enter returns) > ")
    if not choice:
        return
    if choice in keys:
        key = choice
    elif choice in {str(i+1) for i in range(len(keys))}:
        key = keys[int(choice)-1]
    else:
        raise Problem("Select a listed ID.")
    if key in known:
        print("Check job permissions, domain and kind. Existing credentials are never overwritten.")
        return
    if not refs[key] and key in report.bindings:
        from dataclasses import replace
        wizard(c,path,replace(report,bindings={key}),menu,guided=True)
        return
    if len(refs[key]) != 1:
        print("Unknown or conflicting binding type. Review the exact revision with S or W before provisioning.")
        return
    kind = next(iter(refs[key]))
    if kind in SSH_KINDS and key in report.bindings and not any(k==key for k,_ in discover(report)):
        mode = menu(KINDS[kind][0]+" | "+key,{"S":"SSH deployment key | specify destination",
                                         "F":"Configure credential manually","0":"Cancel"})
        if mode=="0":
            return
        if mode=="S":
            from dataclasses import replace
            return wizard(c,path,replace(report,bindings={key}),menu,guided=True)
    if kind in SSH_KINDS and any(k==key for k,_ in discover(report)):
        from dataclasses import replace
        wizard(c,path,replace(report,bindings={key}),menu,guided=True)
        return
    if menu("Provision "+key+" | "+KINDS[kind][0],{"C":"Create in selected job scope","0":"Cancel"})=="C":
        from build_monitor import job_name
        create(c,folder,key,kind,f"Pipeline {kind} | {job_name(path)} | {key}",confirm)

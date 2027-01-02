# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Linux SSH deployment wizard for Secret file bindings."""
import hashlib
import ssh_access as access
from pathlib import Path
import re
import subprocess
from credential_manager import KINDS, create, references

from controller import Problem
from credential_repair import parent, inspect_ids
from terminal import ask, run_external

KIND = KINDS["file"][1]
ID = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}"
USER, TARGET = access.USER, access.TARGET
identity = access.identity


def location(target, key):
    suffix = hashlib.sha256((target + "/" + key).encode()).hexdigest()[:20]
    folder = Path.home().resolve()/".ssh"
    if folder.is_symlink() or folder.resolve() != folder:
        raise access.AccessError("Check the SSH directory.")
    return folder/("jenkins-deploy-" + suffix)


def discover(report):
    found = {}
    kinds = references(report)
    for name, text, _ in report.groovy:
        for m in re.finditer(r"\bfile\s*\(([^()]{1,1500})\)", text):
            cred = re.search(r"""credentialsId\s*:\s*['"]([\w.-]+)['"]""", m[1])
            var = re.search(r"""variable\s*:\s*['"](\w+)['"]""", m[1])
            if not cred or not var or not re.fullmatch(ID, cred[1]) or kinds.get(cred[1]) != {"file"}:
                continue
            for line in text[m.end():].splitlines():
                if "withCredentials" in line:
                    break
                if not re.search(r'\b(?:ssh|scp)\s+-i\s+["]?\$\{?' + re.escape(var[1]) + r'\b', line):
                    continue
                dest = re.search(r"(?<![\w.-])(" + TARGET + r")(?=[:\s])", line)
                # The RunSys pipelines load the account from a separate Groovy file.
                # Keep it unresolved until an operator confirms the actual login.
                if not dest:
                    dest = re.search(r'("[$][{]RUNSYS_DEPLOY_USER[}]"@[A-Za-z0-9][A-Za-z0-9.-]{0,252})(?=[:\s])',line)
                if dest:
                    found[(cred[1], dest[1])] = (name, text, m.start(1)+cred.start(1))
    return found


def confirm(verb, value):
    phrase = verb + " " + value
    if ask("Type " + phrase + " (Tab completes, Enter cancels) > ", completion=phrase) != phrase:
        raise Problem("Cancelled.")


def generate(path):
    access.generate(path,confirm)


def connect(target, command, path, port="22"):
    access.connect(target,command,path,port=port,run_external=run_external)


def authorize(target,public,fingerprint,port="22",menu=None,operator_default=None):
    access.authorize(target,public,fingerprint,ask=ask,confirm=confirm,port=port,run_external=run_external,menu=menu,operator_default=operator_default)


def publish(c, folder, key, data, fingerprint, target=""):
    print("Selected SSH fingerprint", fingerprint)
    create(c, folder, key, "file", f"SSH deployment | {target} | {key} | {fingerprint}", confirm, data=data, lookup=inspect_ids)


def review(text, report):
    for hint in report.findings:
        print(hint)
    for pattern, advice in [
        (r"StrictHostKeyChecking[ =]+no", "Pin the verified host key in the agent and use strict host checking."),
        (r"root@", "Prefer a dedicated deploy account with limited permissions."),
        (r"chmod -R", "Restrict permission changes to required scripts."),
        (r"-f systemctl", "Wait for service stop and start. Check health and keep rollback artifacts."),
        (r"run-unit-tests", "Verify the test script propagates failure before deployment.")]:
        if re.search(pattern, text):
            print(advice)


def context(path,report):
    from build_monitor import job_name
    return f"Pipeline {job_name(path)} | {getattr(report,'status','')} | {', '.join(sorted(report.bindings))}"


def offer(report, menu, path=None):
    title = context(path,report) if path else "Missing credential | "+", ".join(sorted(report.bindings))
    targets = sorted({host for key,host in discover(report) if key in report.bindings})
    if targets:
        title += " | Deployment destination " + ", ".join(targets)
    options = {"B":"Guided credential repair | check access, set up SSH or create credentials",
               "W":"Inspect Jenkins workspace for deployment target",
               "S":"Select local Jenkinsfile at the build revision",
               "0":"Skip repair and review diagnostics"}
    return menu(title,options)


def key_choices(candidate):
    """Check the destination-specific local file without contacting either server."""
    options = {}
    fingerprint = None
    print("Suggested file on this computer |",candidate)
    try:
        try:
            candidate.lstat()
        except FileNotFoundError:
            try:
                Path(str(candidate)+".pub").lstat()
            except FileNotFoundError:
                print("No key found at this path. Generate one if you have no existing deployment key.")
                options["G"] = "Generate a new deployment key here and install its public key"
            else:
                print("Only a public key remains. Locate the original private key or rotate. Files preserved.")
        else:
            fingerprint = identity(candidate)[2]
            print("Local private key readable |",fingerprint)
            print("This path matches the destination, port and credential ID. Compare the fingerprint with your records.")
            print("Server access is still unknown. Test first to avoid installing the same key again.")
            options["I"] = "Recommended if recognized | reuse this key and test SSH first"
    except (OSError,ValueError,subprocess.SubprocessError):
        print("Cannot verify this local key. Check permissions, key format and ssh-keygen. Files preserved.")
    options["F"] = "Choose a different private key on this computer and test it"
    options["L"] = "Create or verify a Linux service account on the destination"
    options["U"] = "Correct the deployment account, host or port"
    options["R"] = "Rotate under a new Jenkins credential ID and keep existing files"
    options["0"] = "Back without selecting a key"
    return options, fingerprint


def resume_id(path,key):
    return hashlib.sha256((path+"|"+key).encode()).hexdigest()[:24]+" "


def wizard(c, path, report, menu, guided=False):
    from session import session
    manual_port = "22"
    print(context(path,report))
    print("Deployment destination = the machine this Pipeline connects to using SSH and SCP.")
    matches = discover(report)
    if guided:
        matches = {pair:value for pair,value in matches.items() if pair[0] in report.bindings}
    if not matches:
        print("No SSH target detected. Check the exact revision with W or S. Enter an approved Secret file ID for manual setup.")
        refs = references(report)
        candidates = sorted(k for k in report.bindings if re.fullmatch(ID,k)
                            and refs.get(k,set()) in (set(),{"file"}))
        if guided:
            if not candidates:
                print("No compatible missing ID. Use B to inspect binding types.")
                return
            for index, candidate in enumerate(candidates,1):
                print(index, candidate)
            number = "1" if len(candidates)==1 else ask("Credential number > ")
            if number not in {str(i+1) for i in range(len(candidates))}:
                return
            manual = candidates[int(number)-1]
            print("Verify",manual,"uses file(...) for an SSH private key in the selected revision.")
            if ask("Confirmed Secret file for SSH? [y/N] > ").lower()!="y":
                return
        else:
            manual = ask("Secret file credential ID (Enter cancels) > ")
        if not manual:
            return
        if not re.fullmatch(ID,manual) or references(report).get(manual,set()) not in (set(),{"file"}):
            raise Problem("Invalid ID or incompatible binding.")
        saved = (session.scope or {}).get("deployment_target","")
        prefix = resume_id(path,manual)
        destination = ""
        if saved.startswith(prefix):
            previous, previous_port = saved[len(prefix):].rsplit(":",1)
            access.validate(previous,previous_port)
            if ask(f"Resume destination {previous}:{previous_port} for {manual}? [y/N] > ").lower()=="y":
                destination,manual_port = previous,previous_port
        if not destination:
            print("Use your existing deployment account. Only choose L if it needs setup.")
            destination = ask("Deployment destination (SSH account@hostname or account@IPv4) > ")
        if not re.fullmatch(TARGET,destination):
            raise Problem("Invalid destination.")
        matches[(manual,destination)] = ("manual configuration","",0)
    pairs = list(matches)
    for i, (key, target) in enumerate(pairs,1):
        print(i, key, target, "|", "missing in build" if key in report.bindings else "source reference")
    choice = "1" if len(pairs)==1 else ask("Binding number > ")
    if choice not in {str(n+1) for n in range(len(pairs))}:
        return
    original, target = pairs[int(choice)-1]
    name, text, offset = matches[(original,target)]
    if target.startswith('"${RUNSYS_DEPLOY_USER}"@'):
        from service_account import DEFAULT
        host = target.split("@",1)[1]
        print("Check RUNSYS_DEPLOY_USER in scripts/deploy-user.groovy at the build revision.")
        user = ask(f"SSH account for {host} (Tab suggests {DEFAULT}, Enter cancels) > ", completion=DEFAULT)
        if not user:
            return
        if not re.fullmatch(USER,user) or user=="root":
            raise Problem("Expected the non-root deployment account.")
        target = user+"@"+host
    key = original
    ports = set(re.findall(r"\b(?:ssh\s+[^\n]*?-p|scp\s+[^\n]*?-P)\s+(\d{1,5})\b",text))
    port = next(iter(ports)) if len(ports)==1 else manual_port
    if len(ports)>1:
        port = ask("Multiple SSH ports found. Confirm destination port > ")
    access.validate(target,port)
    folder = parent(path)
    selected = None
    if not guided:
        review(text, report)
    print("Check target against inventory.",target,"port",port,"| U changes account, host or port.")
    operator_default = None
    pending = ""
    result = ""
    while True:
        value = resume_id(path,key)+target+":"+port
        if (session.scope or {}).get("deployment_target")!=value:
            session.remember("deployment_target",value)
        action = pending or ("W" if guided else menu(result+context(path,report)+" | Deployment destination "+target+":"+port+" | "+key, {
            "W":"Guided setup | key, authorization, SSH test and Secret file",
            "L":"Create or verify deployment service account on Linux",
            "V":"Check visible Jenkins IDs", "G":"Generate dedicated key", "I":"Select existing key",
            "A":"Authorize selected public key", "T":"Test from this computer using a local key",
            "C":"Test and create Jenkins Secret file", "R":"Stage rotation under a new ID",
            "U":"Change SSH account, host or port", "N":"Test stored Jenkins credential from an agent | SSH and SCP",
            "P":"Review Pipeline risks", "0":"Back"}))
        guided, pending = pending in ("L","U","R"), ""
        if action=="0":
            return
        try:
            if action in ("U","L","I","G","R","W","T","A","C"):
                result = ""
            if action=="P":
                review(text, report)
                continue
            from controller import approved_transport
            if not c.auth or not approved_transport(c):
                print("Return to Jenkins login. Choose A to accept HTTP risk, S for an SSH tunnel or H for HTTPS, then sign in and reopen J.")
                ask("Enter to return to diagnostics > ")
                return
            if action=="L":
                from service_account import provision, DEFAULT
                from build_monitor import job_name
                current,host = target.split("@")
                app = re.sub(r"^(qa-|prod-)?runsys-(io-)?","runsys-",job_name(path).split("/")[-1])
                if app not in {"runsys-host-crud-api","runsys-host-web-server","runsys-security-api","runsys-react-ui","runsys-oidc-server"}:
                    app = ""
                target,operator_default = provision(host,port,ask,confirm,menu,run_external,
                    current if current.endswith("-sa") else DEFAULT,app)
                selected = None
                guided = True
                print("Confirm the Jenkinsfile uses",target,"before any deployment. Use a dedicated key for this account.")
                continue
            if action=="U":
                operator_default = None
                current, host = target.split("@")
                user = ask(f"Destination account [{current}] > ") or current
                host = ask(f"Hostname or IPv4 [{host}] > ") or host
                value = ask(f"Port [{port}] > ") or port
                access.validate(user+"@"+host,value)
                target,port,selected = user+"@"+host,str(int(value)),None
                print("Wizard target changed. Update the Pipeline separately before deployment.")
                continue
            if action=="N":
                result = ""
                from ssh_probe import run
                state = run(c,folder,key,target,port,report)
                result = ("PASS | Jenkins SSH + SCP to "+target+" | " if state=="SUCCESS"
                          else "Jenkins SSH + SCP unverified | "+str(state or "cancelled")+" | ")
                print(result,"Application Pipeline was not submitted.")
                continue
            if action=="R":
                new = ask("New credential ID (Enter cancels) > ")
                if not re.fullmatch(ID,new) or new==original or new in inspect_ids(c,folder):
                    raise Problem("Choose a new unused ID.")
                key, selected = new, None
                print("Old access retained. Finish W and review the binding change before retiring the old key.")
                continue
            if action in ("W","V","C"):
                exists = key in inspect_ids(c,folder)
                print(key, "visible, verify kind and scope" if exists else "not visible in default domains")
                if exists:
                    print("The selected build is historical. Visibility today does not prove SSH access.")
                    print("No local private key or credential creation is needed for the Jenkins test.")
                    choice = menu("Resume | "+key+" visible | "+target+":"+port+" | "+context(path,report),{
                        "N":"Recommended | Test Jenkins SSH and SCP as "+target.split("@")[0],
                        "T":"Optional | Test a local key from this computer only",
                        "U":"Change deployment account, host or port",
                        "0":"Return to credential tools"})
                    pending = choice if choice in ("N","T","U") else ""
                    result = "ID visible | N tests Jenkins access | "
                    continue
                if action=="V":
                    result = "ID not visible | W guides setup | "
                    continue
            if action=="T" and not selected:
                candidate = location(target if port=="22" else target+":"+port,key)
                print("Local SSH test only. Jenkins uses its own stored credential.")
                choices, fingerprint = key_choices(candidate)
                local = {k:v for k,v in choices.items() if k in ("I","F")}
                local.update({"N":"Use Jenkins instead | no local private key needed","0":"Cancel local test"})
                pick = menu("Local SSH test | "+target,local)
                if pick=="N":
                    pending="N"
                    continue
                if pick=="F":
                    raw=ask("Absolute local private key path (Enter cancels) > ").strip('"')
                    if not raw:
                        continue
                    candidate=Path(raw).expanduser()
                    fingerprint=identity(candidate)[2]
                elif pick!="I" or not fingerprint:
                    continue
                selected=(candidate,fingerprint)
            expected = None
            if action=="W":
                print("Step 1 | Jenkins will use",key,"for SSH and SCP to",target,"port",port)
                print("This is the deployment key, separate from your login to the Jenkins machine.")
                candidate = location(target if port=="22" else target+":"+port,key)
                choices, expected = key_choices(candidate)
                if not operator_default:
                    print("New service account or blocked administrator login? Choose L first. Use your existing sudo login.")
                    choices = {"L":choices.pop("L"),**choices}
                pick = menu(context(path,report)+" | Deployment key for "+target,choices)
                if pick in ("0","U","R","L"):
                    pending = "" if pick=="0" else pick
                    continue
            else:
                pick = action
            if pick in ("G","I","F"):
                selected = None
                if action!="W":
                    candidate = location(target if port=="22" else target+":"+port,key)
                if pick=="G":
                    generate(candidate)
                elif pick=="F" or (pick=="I" and action!="W"):
                    label = "Absolute local private key path (Enter cancels)" if pick=="F" else f"Local deployment key [{candidate}]"
                    raw = ask(label+" > ").strip('"')
                    if raw:
                        candidate = Path(raw).expanduser()
                    elif pick=="F":
                        guided = True
                        continue
                fingerprint = identity(candidate)[2]
                if pick=="I" and expected and fingerprint!=expected:
                    raise Problem("The key changed after discovery. Choose W to check again.")
                print("Selected", candidate, fingerprint)
                selected = (candidate,fingerprint)
                if action!="W":
                    continue
            if not selected:
                raise Problem("Choose G or I first.")
            candidate, fingerprint = selected
            data, public, actual = identity(candidate)
            if actual != fingerprint:
                raise Problem("Key changed. Select it again.")
            if action=="T":
                print("Test only | This computer will try the selected key. Jenkins credentials and the server stay unchanged.")
            install = action=="A" or (action=="W" and pick=="G")
            while True:
                if install:
                    print("Step 2 | Install only the public key on",target,"using your existing destination login.")
                    authorize(target,public,actual,port,menu,operator_default)
                elif action!="T":
                    print("Step 2 | Leave destination access unchanged. Check the key before installing anything.")
                print("SSH test |" if action=="T" else "Step 3 |", "This computer to",target,"port",port,actual)
                confirm("TEST",target+":"+port)
                try:
                    connect(target,access.test_command(target),candidate,port)
                    break
                except (Problem,access.AccessError,OSError,subprocess.SubprocessError) as exc:
                    result = "SSH TEST FAILED | "
                    if not isinstance(exc,access.AccessError) or install or action!="W":
                        raise
                    print("SSH test failed. No Jenkins credential was stored. Check network, account and host fingerprint.")
                    print("Install only if the destination is correct and this public key needs authorization.")
                    retry = menu("SSH test failed | "+target,{"T":"Retry without changing access",
                        "A":"Install this public key on the destination and test again","0":"Back without storing"})
                    if retry not in ("A","T"):
                        raise Problem("Test cancelled. Choose W to review the key.")
                    install = retry=="A"
            result = "SSH PASSED from this computer | "
            print("PASS | Passwordless SSH succeeded from this computer to",target,"port",port)
            print("Verify the reported machine name above. Jenkins agent access still needs its own test.")
            if action in ("T","A"):
                print("No Jenkins credential was created by this test. No build or deployment ran.")
                next_step = menu("PASS | Local SSH to "+target+":"+port+" | "+context(path,report), {
                    "C":"Review storing this tested key in Jenkins as "+key+" (requires STORE)",
                    "V":"Check if Jenkins already has "+key,
                    "N":"Already stored? Test SSH and SCP from a Jenkins agent",
                    "0":"Finish test only and return to credential tools"})
                if next_step!="C":
                    pending = next_step if next_step in ("V","N") else ""
                    continue
                if identity(candidate)[2]!=actual:
                    result = "Key changed | Test again | "
                    raise Problem("Key changed after testing. Select it again.")
            if action in ("W","C","T","A"):
                print("Step 4 | Store the deployment private key in Jenkins. The operator login is excluded.")
                publish(c,folder,key,data,actual,target)
                if key!=original:
                    print("Review binding change in", name, "line", text.count("\n",0,offset)+1, original,"->",key)
                    print("Keep old access until the new binding passes agent verification. Retire old access separately.")
                result = "Jenkins credential stored | N tests agent access | "
                print("Provisioning finished. N separately tests SSH and SCP. No deployment submitted.")
        except (Problem,access.AccessError) as exc:
            print("Stopped |",exc)
        except (ValueError,OSError,subprocess.SubprocessError):
            print("Check SSH tools, file permissions and connection. Verify prior changes before retrying.")

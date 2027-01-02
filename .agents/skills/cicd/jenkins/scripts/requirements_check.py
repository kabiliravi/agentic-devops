# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Conservative Pipeline evidence. Never evaluate Groovy or replay a logged command."""
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote
import re
import xml.etree.ElementTree as ET

from controller import Problem
import checkout_review
from logbook import event
from runtime import open_setup
from terminal import ask, paint

STEPS = {
    "workflow-basic-steps": "echo error retry timeout sleep catchError deleteDir stash unstash fileExists readFile writeFile withEnv warnError",
    "workflow-durable-task-step": "sh bat powershell pwsh node dir ws",
    "workflow-scm-step": "checkout",
    "workflow-multibranch": "readTrusted resolveScm",
    "pipeline-build-step": "build waitForBuild",
    "pipeline-input-step": "input",
    "pipeline-stage-step": "stage",
    "pipeline-model-definition": "pipeline",
    "pipeline-utility-steps": "readJSON writeJSON readYaml writeYaml readProperties findFiles zip unzip readCSV writeCSV",
    "pipeline-aws": "withAWS s3Upload s3Download awsIdentity",
    "pipeline-maven": "withMaven",
    "credentials-binding": "withCredentials",
    "git": "git",
    "ssh-agent": "sshagent",
    "ssh-steps": "sshCommand sshPut sshGet sshScript",
    "docker-workflow": "withDockerContainer withDockerRegistry docker",
    "kubernetes": "podTemplate container",
    "kubernetes-cli": "withKubeConfig withKubeCredentials",
    "junit": "junit", "htmlpublisher": "publishHTML", "ansicolor": "ansiColor",
    "timestamper": "timestamps", "ws-cleanup": "cleanWs", "email-ext": "emailext",
    "slack": "slackSend", "http_request": "httpRequest", "nodejs": "nodejs",
    "sonar": "withSonarQubeEnv waitForQualityGate", "lockable-resources": "lock",
    "config-file-provider": "configFileProvider", "copyartifact": "copyArtifacts",
    "build-user-vars-plugin": "withBuildUser", "ssh-credentials": "sshUserPrivateKey",
}
# Only reviewed identifiers can be proposed for automatic installation.
BY_STEP = {name: plugin for plugin, names in STEPS.items() for name in names.split()}
BASE = {"workflow-job", "workflow-cps", "git-client", "credentials", "durable-task",
        "workflow-api", "workflow-step-api", "plain-credentials", "structs", "script-security",
        "cloudbees-folder", "scm-api", "pipeline-groovy-lib", "branch-api"}
KNOWN = set(STEPS) | BASE
TOOLS = set(("git bash sh cmd python python3 pip pip3 java javac mvn gradle node npm npx yarn pnpm dotnet "
             "go docker podman kubectl helm terraform tofu ansible ansible-playbook aws az gcloud "
             "jq yq curl wget make gcc zip unzip tar rsync ssh scp sed grep awk pwsh powershell "
             "composer php ruby bundle sonar-scanner trivy packer openssl").split())
SCRIPT = re.compile(r"(?<![\w$/{.-])((?:\./)?[\w./-]+\.(?:sh|bash|ps1|bat|cmd|py|groovy|js))\b", re.I)
SHELL = re.compile(r"""\b(sh|bat|pwsh|powershell)\s*(?:\(\s*)?(?:[^\n'"]{0,100}?\bscript\s*:\s*)?('''|\"\"\"|'|\")(.*?)\2""", re.S)
CALL = re.compile(r"(?<![\w.])([a-zA-Z]\w*)\b(?=\s*(?:\(|\{|['\"]|[a-zA-Z_]\w*\s*:|\.))")
FAILURES = {
    "SCM checkout failed - check access, branch and Git host trust": r"could not read from remote|authentication failed|host key verification failed|couldn't find any revision",
    "Credential unavailable - check scope and ID": r"could not find credentials|credentials?id.+could not be found|credential.+not found",
    "Agent capacity or label mismatch": r"still waiting to schedule|doesn.t have label|no nodes with the label",
    "Script permissions - check executable mode and service identity": r"permission denied|access is denied",
    "Missing file - check checkout, workspace and working directory": r"no such file or directory|cannot find the path|cannot find the file",
    "Shell syntax error - check interpreter, quoting and line endings": r"syntax error|bad interpreter|bad substitution",
    "Jenkins tool configuration unavailable": r"tool type.+does not have|no tool named",
    "Pipeline compilation failed - review Jenkinsfile syntax or shared libraries": r"multiplecompilationerrorsexception|workflowScript:\s*\d+:",
    "Script approval required - review with administrator": r"rejectedaccessexception|scripts not permitted",
    "Build command returned an error - inspect the failing stage": r"script returned exit code [1-9]",
    "Command unavailable on agent": r"command not found|not recognized as an internal|: not found",
}


@dataclass
class Report:
    plugins: set = field(default_factory=set)
    tools: set = field(default_factory=set)
    notes: set = field(default_factory=set)
    scripts: set = field(default_factory=set)
    source: bool = False
    status: str = ""
    checkout: checkout_review.Evidence = field(default_factory=checkout_review.Evidence)
    remotes: set = field(default_factory=set, repr=False)
    findings: list = field(default_factory=list)
    bindings: set = field(default_factory=set)
    groovy: list = field(default_factory=list, repr=False)
    build_nodes: set = field(default_factory=set)


def commands(report, text):
    for line in text.splitlines():
        if line.lstrip().startswith(("#", "//", "REM ")):
            continue
        for piece in re.split(r"[;&|]|\$\(", line):
            words = piece.strip().split()
            while words and (words[0] in ("sudo", "env", "exec", "then", "if", "do", "time", "call") or
                             re.match(r"^\w+=", words[0])):
                words.pop(0)
            if words:
                exe = re.split(r"[/\\]", words[0])[-1].lower().removesuffix(".exe")
                if exe in TOOLS:
                    report.tools.add(exe)
                if exe in ("mvnw", "gradlew"):
                    report.tools.add("java")
                    report.notes.add("Check build wrapper file, execute bit and matching JDK.")
        for match in SCRIPT.finditer(line):
            value = match[1].removeprefix("./")
            if ".." not in value.split("/") and not value.startswith("/") and len(value) <= 160:
                report.scripts.add(value)


def scan(report, text):
    report.source = True
    report.plugins.update(("workflow-cps", "workflow-job"))
    text = re.sub(r"(?m)^[ \t]*//[^\n]*|/\*.*?\*/", " ", text, flags=re.S)
    def extract(match):
        kind, _, body = match.groups()
        report.tools.add({"bat": "cmd", "sh": "sh"}.get(kind, kind))
        commands(report, body)
        return kind + "()"
    masked = SHELL.sub(extract, text)
    if re.search(r"@Library|\blibrary\s*[( '\"]", masked):
        report.plugins.add("pipeline-groovy-lib")
        report.notes.add("Check shared library versions and configure their retrieval separately.")
    for match in re.finditer(r"""\bload\s*\(?\s*['"]([\w./-]+\.groovy)['"]""", masked):
        if ".." not in match[1].split("/") and len(match[1]) <= 160:
            report.scripts.add(match[1])
    masked = re.sub(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*" """.strip(), " STRING ", masked)
    for step in re.findall(r"(?<![\w.])([a-zA-Z]\w*)\s+STRING", masked):
        if step in BY_STEP:
            report.plugins.add(BY_STEP[step])
    for step in CALL.findall(masked):
        if step in BY_STEP:
            report.plugins.add(BY_STEP[step])
    for step in re.findall(r"(?m)^\s*(echo|sh|bat|git|load|error|sleep|junit|stash|unstash|readFile|writeFile)\b", text):
        if step in BY_STEP:
            report.plugins.add(BY_STEP[step])
    if re.search(r"\btools\s*\{", masked):
        report.notes.add("Confirm named tool installations under Manage Jenkins > Tools.")
    if re.search(r"\b(?:label|agent)\b", masked):
        report.notes.add("Verify online agents, label expressions and container images.")
    if re.search(r"\bagent\s*\{\s*docker(?:file)?\b", masked):
        report.plugins.add("docker-workflow")
    if "workflow-durable-task-step" in report.plugins:
        report.plugins.add("durable-task")
    if "docker-workflow" in report.plugins:
        report.tools.add("docker")
    if "git" in report.plugins:
        report.tools.add("git")


def local_scan(report, source, root):
    base = root.resolve(strict=True)
    if not base.is_dir():
        raise Problem("Choose a local checkout directory.")
    seen = set()
    queue = [source]
    total = 0
    while queue and len(seen) < 24:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        if not re.fullmatch(r"[\w./ -]{1,240}", name) or name.startswith("/") or ".." in name.split("/"):
            report.notes.add("Unsafe or dynamic script path skipped.")
            continue
        path = (base / name).resolve()
        if not path.is_relative_to(base) or not path.is_file():
            report.notes.add("Missing or outside checkout (may be generated): " + name)
            continue
        try:
            with path.open("rb") as stream:
                data = stream.read(1048577)
            total += len(data)
            if len(data) > 1048576 or total > 4194304:
                report.notes.add("Source size limit reached. Review remaining scripts manually.")
                break
            text = data.decode("utf-8-sig")
        except (UnicodeError, OSError):
            report.notes.add("Unreadable script: " + name)
            continue
        if name == source or name.endswith(".groovy"):
            report.groovy.append((name, text, path))
            scan(report, text)
        elif name.endswith((".sh", ".bash", ".ps1", ".bat", ".cmd")):
            commands(report, text)
            if name.endswith((".sh", ".bash")) and b"\r\n" in data:
                report.notes.add("Check CRLF shell script: " + name)
            if name.endswith((".sh", ".bash")) and not path.stat().st_mode & 0o111:
                report.notes.add("Check executable permission if invoked directly: " + name)
        else:
            report.notes.add("Inspect runtime and packages for " + name)
        queue.extend(sorted(report.scripts - seen - set(queue)))
    if queue:
        report.notes.add("Script count limit reached. Review remaining scripts manually.")


def diagnose(report, text):
    """Project failure signatures into bounded diagnostics without copying raw console lines."""
    # Keep daemon errors even when Jenkins appends them after End of Pipeline.
    mount = re.search(r"(?im)bind source path does not exist:\s*([^\r\n]*)", text)
    if mount:
        path = mount[1].strip().removesuffix(".")
        # Only persist the known system path. Other paths can contain sensitive values.
        detail = "/etc/ssh/ssh_known_hosts" if path == "/etc/ssh/ssh_known_hosts" else "[see full console]"
        report.findings.insert(0, "Docker bind source path does not exist: " + detail +
                               ". Check the source on the Docker daemon host before container startup.")
    failed = continued = False
    for line in text.splitlines():
        line = line.strip()
        if failed and line.startswith("[Pipeline] { ("):
            continued = True
        if re.match(r"--- FAIL: Test\w+", line) or re.match(r"FAIL\s+\S+\s+(?:\[build failed\]|\d)", line):
            failed = True
        if "could not match actual sql" in line and "expected regexp" in line:
            tables = re.findall(r"\bFROM\s+\x60([A-Za-z0-9_]{1,64})\x60", line, re.I)
            detail = (" Actual table " + tables[0] + ", expected " + tables[1] + ".") if len(tables)==2 and tables[0]!=tables[1] else ""
            report.findings.append("SQL mock mismatch." + detail + " Verify schema and ORM mapping before correcting the test expectation.")
        if line.lower().startswith("panic: not valid url"):
            report.findings.append("URL validation panic. Compare the test fixture with the parser contract. Check scheme requirements and return validation errors instead of panicking.")
        method = re.search(r"does not implement [\w.]+ \(missing method (\w{1,80})\)", line)
        if method:
            report.findings.append("Interface mismatch. Missing method " + method[1] + ". Regenerate the mock from the current interface and compile service tests.")
        missing = re.fullmatch(r"ERROR: Could not find credentials entry with ID '([A-Za-z0-9_.-]{1,128})'", line)
        if missing:
            report.bindings.add(missing[1])
    if failed:
        report.findings.insert(0, "Go tests failed. Run go test ./... from the module root and resolve failures before deploying.")
    if continued:
        report.findings.insert(0, "Release risk. Pipeline advanced after failed tests. Check script exit codes, pipes, returnStatus and catchError. Block deployment until tests pass.")
    report.findings = list(dict.fromkeys(report.findings))[:12]


def console(report, text):
    report.build_nodes.update(re.findall(r"(?m)^Running on ([A-Za-z0-9_. -]{1,80}) in [^\r\n]+",text))
    diagnose(report, text)
    report.checkout.read(text)
    count = 0
    for line in text.splitlines():
        step = re.fullmatch(r"\[Pipeline\] (\w+)", line)
        if step and step[1] in BY_STEP and count < 400:
            report.plugins.add(BY_STEP[step[1]])
            event("STEP", step[1])
            count += 1
        outcome = re.fullmatch(r"Finished: (SUCCESS|FAILURE|ABORTED|UNSTABLE|NOT_BUILT)", line)
        if outcome:
            event("RESULT", outcome[1])
    for label, pattern in FAILURES.items():
        if re.search(pattern, text, re.I):
            report.notes.add(label)
            event("BUILD", label)
    for line in sorted(set(re.findall(r"(?i)\bWorkflowScript:\s*(\d{1,7}):", text)))[:8]:
        report.notes.add("Compilation error at Jenkinsfile line " + line)
    for symbol in re.findall(r"""(?i)Invalid (?:option|agent|tool|trigger|parameter) type\s+['"]?([\w-]+)""", text):
        plugin = {"dockerfile": "docker-workflow", "kubernetes": "kubernetes"}.get(symbol, BY_STEP.get(symbol))
        if plugin:
            report.plugins.add(plugin)
            report.notes.add(f"Unrecognized {symbol} - verify {plugin}, syntax and version.")
    if re.search(r"""Invalid agent type\s+['"]?docker(?:file)?\b""", text, re.I):
        report.plugins.update(("pipeline-model-definition", "docker-workflow"))
        report.tools.add("docker")
        report.notes.add("Declarative compilation failed before agent allocation. "
                         "Check Docker Pipeline (docker-workflow) on the controller first.")
        report.notes.add("After compilation, verify Docker CLI and daemon access on the selected agent.")
    for step in re.findall(r"No such DSL method ['\"](\w+)['\"]", text):
        plugin = BY_STEP.get(step)
        if plugin:
            report.plugins.add(plugin)
            report.notes.add("Unknown DSL step " + step + " - check " + plugin + " and its version.")
            event("DSL", step + " -> " + plugin)
        else:
            report.notes.add("Unmapped DSL method - check shared libraries and spelling.")
            event("DSL", "Unmapped step")
    for tool in re.findall(r"(?im)(?:^|[\s:'])([a-z0-9.-]+)[':]?\s*(?:command not found|not found|is not recognized)", text):
        if tool.lower() in TOOLS:
            report.tools.add(tool.lower())
            report.notes.add("Check agent PATH for " + tool.lower())
            event("AGENT", "unavailable " + tool.lower())
    for tool, state in re.findall(r"(?m)^CLI_TOOL ([\w.-]+) (FOUND|MISSING)\s*$", text):
        if tool in TOOLS:
            report.tools.add(tool)
            report.notes.add("Probe " + state + " | " + tool)
            event("PROBE", tool + " " + state)


def config(report, data):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise Problem("Unsupported XML declaration.")
    root = ET.fromstring(data)
    for node in root.iter():
        plugin = node.get("plugin", "").partition("@")[0]
        if plugin in KNOWN:
            report.plugins.add(plugin)
        elif re.fullmatch(r"[a-z][a-z0-9-]{1,70}", plugin):
            report.notes.add("Review additional configuration plugin: " + plugin)
    if root.tag not in ("flow-definition", "project", "matrix-project", "maven2-moduleset") and root.find("definition") is None:
        report.notes.add("Unrecognized job type or sign-in page. Verify config.xml access.")
    if root.tag == "flow-definition":
        report.plugins.update(("workflow-job", "workflow-cps"))
    for remote in root.findall(".//hudson.plugins.git.UserRemoteConfig"):
        report.remotes.add((remote.findtext("credentialsId", ""), checkout_review.repository(remote.findtext("url", ""))))
    if root.find(".//hudson.plugins.git.UserRemoteConfig") is not None:
        report.plugins.update(("git", "git-client", "workflow-scm-step"))
        report.tools.add("git")
    if root.findtext(".//credentialsId"):
        report.plugins.add("credentials")
        if root.findtext(".//url", "").startswith(("ssh://", "git@")):
            report.plugins.add("ssh-credentials")
    for builder in root.findall(".//hudson.tasks.Shell") + root.findall(".//hudson.tasks.BatchFile"):
        commands(report, builder.findtext("command", ""))
        report.source = True
    inline = root.findtext("definition/script")
    if inline:
        report.groovy.append(("inline Pipeline", inline, None))
        scan(report, inline)
    return root.findtext("definition/scriptPath") or "Jenkinsfile"


def workspace_scan(c, path, script, report):
    # Read only explicitly selected workspace sources on this controller.
    if not re.fullmatch(r"[A-Za-z0-9_./ -]{1,240}", script) or any(
            part in ("", ".", "..") for part in script.split("/")):
        report.notes.add("Invalid workspace script path. Choose a local checkout.")
        return
    if "jenkinsfile" not in script.lower() and not script.endswith(".groovy"):
        report.notes.add("For nonstandard Pipeline filenames use the local checkout option.")
        return
    queue, seen, total = [script], set(), 0
    while queue and len(seen) < 12:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        if not re.fullmatch(r"[A-Za-z0-9_./ -]{1,240}", name) or any(
                part in ("", ".", "..") or part.startswith(".") for part in name.split("/")):
            report.notes.add("Skipped unsafe workspace path.")
            continue
        try:
            code, headers, data = c.request(path + "ws/" + quote(name))
            total += len(data)
            if total > 4194304:
                report.notes.add("Workspace scan limit reached.")
                break
            if code != 200 or "text/html" in headers.get("Content-Type", "") or len(data) > 1048576:
                report.notes.add(f"Workspace file unavailable ({code}): {name}")
                continue
            text = data.decode("utf-8-sig")
        except (Problem, UnicodeError):
            report.notes.add("Cannot read workspace source: " + name)
            continue
        if name == script or name.endswith(".groovy"):
            report.groovy.append((name, text, None))
            scan(report, text)
        elif name.endswith((".sh", ".bash", ".cmd", ".bat", ".ps1")):
            commands(report, text)
        else:
            report.notes.add("Review language dependencies: " + name)
        queue.extend(sorted(report.scripts - seen - set(queue)))
    if queue:
        report.notes.add("Workspace file limit reached. Use a local checkout for additional analysis.")
    report.notes.add("Workspace may differ from the selected build. Confirm the revision.")


def inspect(c, path, xml=None, local=None, build="lastBuild"):
    report = Report()
    script = "Jenkinsfile"
    try:
        if xml is None:
            code, _, xml = c.request(path + "config.xml")
            if code != 200:
                raise Problem("Unavailable configuration")
        script = config(report, xml)
    except (Problem, ET.ParseError, ValueError):
        report.notes.add("Job configuration unavailable. Verify Job/Read and Extended Read access.")
    if local == "workspace":
        workspace_scan(c, path, script, report)
    elif local:
        local_scan(report, local[0] or script, local[1])
    if build:
        try:
            meta = c.read(path + build + "/", "number,building,result")
            state = "RUNNING" if meta.get("building") else meta.get("result")
            number = meta.get("number")
            if not isinstance(number, int) or state not in ("RUNNING", "SUCCESS", "FAILURE", "ABORTED", "UNSTABLE", "NOT_BUILT"):
                raise Problem("Unknown build state")
            report.status = f"Build #{number} {state}"
            event("BUILD", report.status)
            from build_monitor import capture
            capture(c, path, number, state, report, announce=False)
        except Problem:
            report.notes.add("Build evidence unavailable, too large or no build yet.")
    return report


def offline():
    report = Report()
    try:
        logfile = Path(ask("Local Jenkins console log file > ").strip().strip('"')).expanduser()
        if not logfile.is_file() or logfile.stat().st_size > 4194304:
            print("Choose a regular console log up to 4 MiB.")
            return
        console(report, logfile.read_bytes().decode("utf-8-sig", "replace"))
        source = ask("Local Jenkinsfile at the build revision (Enter for log only) > ").strip().strip('"')
        if source:
            path = Path(source).expanduser().resolve(strict=True)
            if not path.is_file():
                print("Choose a Jenkinsfile, not a directory.")
                return
            local_scan(report, path.name, path.parent)
        plan = checkout_review.preview(report)
        report_job(report, connected=False)
        if plan:
            checkout_review.draft(plan)
    except (OSError, ValueError, Problem):
        print("Check file paths and read permissions.")


def inventory(c, report):
    payload = c.read("pluginManager/", "plugins[shortName,version,active,enabled,dependencies[shortName,optional,version]]")
    plugins = payload.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        raise Problem("Plugin inventory unavailable. Check access in Manage Jenkins > Plugins.")
    installed = {p["shortName"]: p for p in plugins}
    required = set(report.plugins)
    queue = list(required)
    while queue:
        name = queue.pop()
        for dependency in installed.get(name, {}).get("dependencies") or []:
            child = dependency.get("shortName", "")
            if (dependency.get("optional") is False and re.fullmatch("[A-Za-z0-9_.-]+", child)
                    and child not in required):
                required.add(child)
                queue.append(child)
    missing = required - installed.keys()
    inactive = {name for name in required - missing if installed[name].get("active") is not True
                or installed[name].get("enabled") is False}
    active = required - missing - inactive
    if not missing:
        print("MISSING | None detected" + (" in available evidence (partial scan)" if not report.source else ""))
    for state, items, color in (("MISSING", missing, "1;31"), ("INACTIVE", inactive, "1;33"),
                                ("ACTIVE", active, "1;32")):
        if state == "MISSING" and not items:
            continue
        print(paint(state, color), ", ".join(sorted(items)) or "none")
        for name in sorted(items):
            event("PLUGIN", state + " " + name)
    if inactive:
        print("Inspect disabled plugins, dependency conflicts and pending restarts in Manage Jenkins.")
    if missing:
        print("Review candidates before installing. Historical errors and unused steps can be stale.")
    if "docker-workflow" in missing:
        print("Docker Pipeline is missing. Use P and enter docker-workflow after review, then R to verify activation.")
    elif "docker-workflow" in inactive:
        print("Docker Pipeline is installed but inactive. Check enablement and plugin load failures before retrying.")
    elif "docker-workflow" in active:
        print("Docker Pipeline is active. If the agent type is still rejected, check Declarative "
              "(pipeline-model-definition) compatibility and validate the Jenkinsfile on this controller.")
    return missing, inactive, installed


def report_job(report, connected=True):
    for hint in dict.fromkeys(report.findings):
        print("Diagnosis |", hint)
    for key in sorted(report.bindings):
        print("Missing Pipeline credential |", key, "| Check withCredentials type and job scope.")
    print(paint("JOB CHECK  |  " + (report.status or "configuration only")))
    if not report.source:
        print("PARTIAL | No Pipeline source.", "Choose S for a checkout or W for an available workspace."
              if connected else "Select a local Jenkinsfile to locate the failing step.")
        event("CHECK", "No source available")
    if report.tools:
        print("Agent tools to verify:", ", ".join(sorted(report.tools)))
        event("TOOLS", ", ".join(sorted(report.tools)))
    if report.scripts:
        print("Script references:", ", ".join(sorted(report.scripts)[:24]))
    for note in sorted(report.notes)[:24]:
        print(paint("REVIEW", "33"), note)
    print("Static hints only. Verify plugin versions, dynamic libraries, agent labels and PATH.")


def pick_plugins(installed, allowed, attempted):
    available = KNOWN - installed.keys() - attempted
    if allowed:
        print("Suggested for this job:", ", ".join(sorted(allowed)))
    print("Other catalog IDs are optional. Absence alone does not explain a failed build.")
    while True:
        raw = ask("Plugin IDs or Pipeline steps, comma-separated (? lists catalog, blank cancels): ").strip()
        if not raw:
            return set()
        if raw == "?":
            print("Absent catalog IDs (not all required):", ", ".join(sorted(available)) or "none")
            continue
        selected = {BY_STEP.get(word, word) if word not in KNOWN else word
                    for word in raw.replace(",", " ").split()}
        for name in sorted(selected & installed.keys()):
            item = installed[name]
            state = "active" if item.get("active") and item.get("enabled") is not False else "inactive"
            print(name, "is already installed and", state)
        if selected & attempted:
            print("Already submitted. Inspect Manage Jenkins > Plugins before retrying.")
        if selected - KNOWN - installed.keys():
            print("Unrecognized ID. Use ? for supported plugins or Manage Jenkins > Plugins.")
            continue
        selected &= available
        if selected - allowed:
            print("Manual additions, not detected as requirements:", ", ".join(sorted(selected - allowed)))
        return selected


def install_plugins(c, selected):
    if not c.auth:
        raise Problem("Authenticate with plugin administration permission.")
    if not selected or not selected <= KNOWN:
        raise Problem("Use Manage Jenkins for unrecognized dependencies.")
    names = ",".join(sorted(selected))
    if c.health().get("quietingDown") is True:
        raise Problem("Controller draining. Recheck after maintenance.")
    print("Controller", c.url, "| install", names)
    print("Controller-wide change from configured Jenkins update sites. Dependencies may be added")
    print("or updated. Allow disk, network and downtime. A restart may be needed and is never forced.")
    print("Verify core compatibility, maintenance window and a tested JENKINS_HOME backup.")
    print("Uninstall may not restore configurations. Restore the matching snapshot for rollback.")
    if getattr(c, "http_opt_in", False):
        print("WARNING | Unencrypted administration. Use a trusted HTTPS controller or SSH tunnel.")
    if ask(f"Type INSTALL {names} to submit once: ", completion="INSTALL " + names) != "INSTALL " + names:
        return False
    root = ET.Element("jenkins")
    for name in sorted(selected):
        ET.SubElement(root, "install", plugin=name + "@0")
    event("INSTALL", "requested " + names)
    code, headers, _ = c.request("pluginManager/installNecessaryPlugins",
                                 body=ET.tostring(root), mime="application/xml")
    if code not in (200, 201, 202, 302, 303) or (code in (302, 303)
            and "/pluginManager/updates" not in headers.get("Location", "")):
        raise Problem(f"HTTP {code}. Inspect Update Center before retrying. Check permissions and compatibility.")
    print("Request submitted. Check Manage Jenkins > Plugins for progress and failures.")
    return True


def guided_ssh(c, path, report, menu, local, build):
    from contextlib import ExitStack
    with ExitStack() as scope:
        return _guided_ssh(c, path, report, menu, local, build, scope)


def secure_job_client(c, scope, title):
    from credential_manager import secure
    from controller import approved_transport
    if not approved_transport(c):
        from workflow import secure_address
        from controller import Controller
        print("Use the Jenkins HTTPS API directly for managed or container installations. SSH forwarding is optional for HTTP-only servers.")
        url = secure_address(c, repair=True)
        if not url:
            return
        if url == c.url and approved_transport(c):
            secure(c)
            return c
        if url == "SSH":
            from repair_tunnel import open_tunnel
            c = scope.enter_context(open_tunnel(c,title))
            if c is None:
                return
        else:
            c = Controller(url)
            if c.parts.scheme != "https":
                raise Problem("Expected HTTPS.")
            c.login()
    secure(c)
    if c.http_opt_in is True:
        print("Approved HTTP session | API tokens, credentials and configuration can be intercepted or changed.")
    return c


def _guided_ssh(c, path, report, menu, local, build, scope):
    from deployment import wizard, context, discover
    from credential_manager import secure, references, manage
    print(context(path,report))
    original = c
    c = secure_job_client(c,scope,context(path,report))
    if c is None:
        return
    if c is not original:
        print("Rechecking job and build on",c.url,path,build)
        fresh = inspect(c,path,None,local,build)
        if not fresh.bindings or fresh.bindings != report.bindings or fresh.status != report.status:
            print("Build or missing IDs changed. Reopen J on the verified Jenkins machine.")
            return
        report = fresh
    secure(c)
    refs = references(report)
    if len(report.bindings)==1:
        key = next(iter(report.bindings))
        if not refs.get(key) or (refs[key] in ({"file"},{"sshUserPrivateKey"}) and any(k==key for k,_ in discover(report))):
            return wizard(c,path,report,menu,guided=True)
    return manage(c,path,report,menu)


def review(c, path, menu, xml=None, standalone=False, build="lastBuild", local=None, first_scan=False):
    attempted = set()
    offered = set()
    while True:
        report = inspect(c, path, xml, local, None if xml is not None else build)
        plan = checkout_review.preview(report)
        report_job(report)
        suggested = None
        ev = report.checkout
        if (ev.initial_fetch and ev.failed and not ev.ambiguous and ev.protocol=="HTTPS"
                and not first_scan and "scm" not in offered):
            offered.add("scm")
            from credential_repair import initial_checkout
            if initial_checkout(report,menu,c,path):
                return False
        if report.bindings and not first_scan:
            from deployment import discover, offer
            signature = (tuple(sorted(report.bindings)), tuple(sorted(discover(report))))
            if signature not in offered:
                offered.add(signature)
                suggested = offer(report, menu, path)
                if suggested == "B":
                    guided_ssh(c,path,report,menu,local,build)
                    return False
                elif suggested == "W":
                    local = "workspace"
                    continue
        try:
            missing, inactive, installed = inventory(c, report)
        except Problem as exc:
            print("UNKNOWN |", exc)
            report.notes.add("Inventory unknown")
            missing, inactive, installed = set(), set(), None
            event("PLUGIN", "inventory unavailable")
        allowed = (missing & KNOWN) - attempted
        if installed is not None:
            for name in sorted(attempted):
                entry = installed.get(name)
                if entry and entry.get("active") and entry.get("enabled") is not False:
                    print("Verified active:", name)
                elif entry:
                    print("Installed but inactive:", name)
                else:
                    print("Pending or failed:", name, "| Check Update Center.")
        if missing - KNOWN:
            print("Inspect missing transitive dependencies in Jenkins. Only catalog IDs can be submitted here.")
        if (not report.checkout.requests and not report.remotes and not standalone
                and not missing and not inactive and report.source and not report.notes and not report.tools):
            return True
        options = {"R": "Recheck job and plugin inventory", "S": "Scan local repository checkout",
                   "T": "Test agent commands with a separate probe job"}
        if xml is None and not report.bindings:
            options["E"] = "Deployment SSH wizard | authorize, test, create SSH credential or rotate"
        if report.bindings or report.groovy:
            options["B"] = "Manage Pipeline credentials | inspect scope and provision missing IDs"
        if report.checkout.requests or report.groovy or report.remotes:
            options["G"] = "Check HTTPS / SSH checkout credentials and create missing IDs"
        if plan:
            options["A"] = "Review checkout fix and create draft or apply locally"
        if "docker" in report.tools and not report.checkout.docker:
            print("Use D to install Docker on the Jenkins machine via SSH. Verify the executor first.")
            options["D"] = "Docker CLI setup on Jenkins host / agent"
        if report.tools & {"java", "javac"}:
            options["J"] = "Java setup on Jenkins host / agent"
        if report.tools & {"python", "python3", "pip", "pip3"}:
            options["Y"] = "Python setup on Jenkins host / agent"
        if xml is None:
            options["W"] = "Read Jenkins workspace Jenkinsfile and referenced scripts"
        count = str(len(allowed)) if installed is not None else "unknown"
        options["I"] = f"Install all suggested missing plugins ({count})"
        options["P"] = "Pick plugins to install by ID or Pipeline step"
        if not standalone:
            options["C"] = "Continue to the original confirmation"
        options["0"] = "Back / cancel"
        key = "S" if first_scan or suggested == "S" else menu("Prerequisites", options)
        first_scan = False
        if key == "0":
            return False
        if key == "C":
            return True
        if key in ("D", "J", "Y"):
            open_setup({"D": "docker-setup", "J": "java", "Y": "python"}[key], c.parts.hostname)
            continue
        if key == "E":
            from deployment import wizard
            wizard(c, path, report, menu)
            return False
        if key == "B" and report.bindings:
            guided_ssh(c,path,report,menu,local,build)
            return False
        if key == "B":
            from credential_manager import manage
            manage(c,path,report,menu)
            return False
        if key == "G":
            from credential_repair import repair
            repair(c, path, report, menu)
            return False
        if key == "A" and plan:
            checkout_review.draft(plan)
        elif key == "W":
            local = "workspace"
        elif key == "S":
            from session import session
            directory = session.ask("checkout_dir", "Local checkout directory", automatic=False)
            if directory:
                base = Path(directory.strip('"')).resolve()
                if not base.is_dir():
                    print("Directory unavailable.")
                    continue
                session.remember("checkout_dir", str(base))
                script = session.ask("checkout_file", "Relative Jenkinsfile (! for job setting)", automatic=False)
                if script:
                    session.remember("checkout_file", script)
                local = (script, base)
        elif key == "T":
            from probe import run
            run(c, report.tools, report)
        elif key in ("I", "P"):
            if installed is None:
                print("Installation blocked until Jenkins returns the plugin inventory. Check permissions.")
                continue
            if key == "I" and not allowed:
                print("No new suggestions to install. Scan with S or W, or choose P for a known plugin.")
                continue
            selected = allowed if key == "I" else pick_plugins(installed, allowed, attempted)
            if selected:
                try:
                    if install_plugins(c, selected):
                        attempted.update(selected)
                except Problem as exc:
                    print("Installation not verified |", exc)
                    print("Inspect Update Center before submitting again.")

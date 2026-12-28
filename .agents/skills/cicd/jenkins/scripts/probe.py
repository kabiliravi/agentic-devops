# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""An independent, sandboxed, command-discovery Pipeline. No application checkout."""
import re
import xml.etree.ElementTree as ET

from controller import Problem
from logbook import event
from requirements_check import TOOLS
from terminal import ask


def script_for(label, tools):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}", label):
        raise Problem("Use a single exact trusted agent label.")
    if not tools or not tools <= TOOLS:
        raise Problem("Select only supported tool names.")
    lines = ["timeout(time: 3, unit: 'MINUTES') {", f"  node('{label}') {{"]
    for i, name in enumerate(sorted(tools)):
        lines.extend([
            f"    def found{i} = isUnix() ?",
            f"      sh(script: 'set +x; command -v {name} >/dev/null 2>&1', returnStatus: true) :",
            f"      bat(script: '@where.exe {name} >NUL 2>&1', returnStatus: true)",
            f"    echo 'CLI_TOOL {name} ' + (found{i} == 0 ? 'FOUND' : 'MISSING')"
        ])
    return "\n".join(lines + ["  }", "}", ""])


def run(c, suggestions, report=None):
    if not c.auth:
        raise Problem("Login required for a probe job.")
    from session import session
    from workflow import job_path
    print("Independent Pipeline | requires Pipeline basic steps and durable task support.")
    print("Checks executable discovery only. No deployment scripts or repository commands run.")
    print("Allowed:", " ".join(sorted(TOOLS)))
    default = " ".join(sorted(suggestions & TOOLS))
    selected = set(ask(f"Tools separated by spaces [{default}]: ").split()) or set(default.split())
    from node_picker import choose
    label = choose(c,report)
    if not label:
        return
    script = script_for(label, selected)
    session.remember("agent_label", label)
    return submit(c,label,script,selected)


def submit(c,label,script,selected,required_folder=None):
    from session import session
    from workflow import job_path
    if required_folder is not None:
        import secrets
        from build_monitor import job_name
        prefix = job_name(required_folder)+"/" if required_folder else ""
        suggested = prefix+"cli-probe-ssh-"+secrets.token_hex(4)
        name = ask(f"Separate SSH test job [{suggested}] (Enter accepts, ! cancels) > ") or suggested
        if name=="!":
            return
    else:
        name = session.ask("probe_job", "New probe job path in a test folder", automatic=False)
    route = job_path(name)
    parent, _, leaf = name.rpartition("/")
    folder = job_path(parent) if parent else ""
    if required_folder is not None and folder != required_folder:
        raise Problem("Use the same folder as the source job.")
    if not leaf.startswith("cli-probe-"):
        raise Problem("Use a new job name beginning with cli-probe- to keep application jobs separate.")
    session.remember("probe_job", name)
    if c.health().get("quietingDown"):
        raise Problem("Controller is draining.")
    items = c.read(folder, "jobs[name]").get("jobs")
    if not isinstance(items, list) or any(j["name"].casefold() == leaf.casefold() for j in items):
        raise Problem("Cannot verify a free name. Existing jobs are never reused. Use J to read probe results.")
    print(c.url, "|", name, "| agent", label, "|", " ".join(sorted(selected)))
    print("Creates a separate enabled job. Uses controller storage. Build may provision a paid agent.")
    print("Preserve evidence before manually removing the probe after review. Charges cannot be undone.")
    if ask(f"Type CREATE {name} to create only the probe: ", completion="CREATE " + name) != "CREATE " + name:
        return
    job = ET.Element("flow-definition")
    definition = ET.SubElement(job, "definition", {"class": "org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition"})
    ET.SubElement(definition, "script").text = script
    ET.SubElement(definition, "sandbox").text = "true"
    ET.SubElement(job, "disabled").text = "false"
    code, _, _ = c.request(folder + "createItem", {"name": leaf}, ET.tostring(job), "application/xml")
    if code not in (200, 201):
        raise Problem(f"HTTP {code}. Check probe creation before retrying.")
    print("Probe created. Check its configuration in Jenkins before approving the build.")
    if ask(f"Type BUILD {name} to use agent time: ", completion="BUILD " + name) != "BUILD " + name:
        return
    code, _, raw = c.request(route + "config.xml")
    if code != 200 or b"<!" in raw:
        raise Problem("Cannot verify probe configuration.")
    checked = ET.fromstring(raw)
    if (checked.tag != "flow-definition" or checked.findtext("definition/script") != script
            or checked.findtext("definition/sandbox") != "true"
            or checked.find("definition").get("class") != definition.get("class")):
        raise Problem("Unexpected probe configuration. Build cancelled.")
    code, headers, _ = c.request(route + "build", body=b"")
    from build_monitor import submitted
    return submitted(c, route, code, headers)

# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Select a Jenkins executor for a separate, approved verification job."""
from collections import Counter
import re

from controller import Problem
from terminal import ask
from menus import menu

LABEL = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}"
TREE = "computer[displayName,offline,temporarilyOffline,idle,numExecutors,assignedLabels[name],monitorData[hudson.node_monitors.ArchitectureMonitor]]"


def inventory(c):
    try:
        rows = c.read("computer/", TREE).get("computer")
    except Problem:
        rows = c.read("computer/", TREE.split(",monitorData")[0]+"]").get("computer")
    if not isinstance(rows,list):
        raise Problem("No Jenkins node inventory.")
    return rows


def candidates(rows, hints, linux):
    parsed=[]
    counts=Counter()
    for row in rows:
        if not isinstance(row,dict):
            continue
        name=str(row.get("displayName") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_(). -]{1,100}",name):
            name="unnamed node"
        labels={x.get("name") for x in row.get("assignedLabels") or []
                if isinstance(x,dict) and isinstance(x.get("name"),str) and re.fullmatch(LABEL,x["name"])}
        counts.update(labels)
        parsed.append((row,name,labels))
    options=[]
    for row,name,labels in parsed:
        arch=str((row.get("monitorData") or {}).get("hudson.node_monitors.ArchitectureMonitor") or "")
        system=next((os for os in ("Linux","Windows","Mac OS","Darwin","FreeBSD","SunOS") if os.lower() in arch.lower()),"OS unknown")
        built_in = name.lower() in {"built-in node","(built-in)","built-in","master","jenkins"} or str(row.get("_class","")).endswith("$MasterComputer")
        preferred=[name]+(["built-in","master"] if built_in else [])
        unique=[label for label in labels if counts[label]==1]
        label=next((item for item in preferred if item in unique),None)
        if not label and unique:
            label=sorted(unique)[0]
        reason=""
        if row.get("offline") is not False or row.get("temporarilyOffline"):
            reason="offline or status unknown"
        elif not isinstance(row.get("numExecutors"),int) or row["numExecutors"]<1:
            reason="no active executors configured"
        elif linux and system not in ("Linux","OS unknown"):
            reason="Linux required"
        elif not label:
            reason="no unique usable label reported"
        if reason:
            print("Unavailable |",name,"|",reason)
            continue
        match=name in hints or (built_in and "Jenkins" in hints)
        state="idle" if row.get("idle") else "may queue"
        options.append((match,system=="Linux",name,label,f"{name} | {label} | {system} | {state}"))
    return sorted(options,key=lambda x:(not x[0],not x[1],x[2]))


def choose(c,report=None,linux=False):
    hints=getattr(report,"build_nodes",set())
    print("Choose the Jenkins machine that runs the test, separate from the SSH destination.")
    print("Choose only a trusted machine." + (" Confirm Linux if the OS is unknown." if linux else ""))
    if hints:
        print("Selected build ran on",", ".join(sorted(hints)))
    while True:
        try:
            nodes=candidates(inventory(c),hints,linux)
        except Problem:
            print("Cannot list Jenkins nodes. Check Jenkins read access or enter a trusted label manually.")
            nodes=[]
        if not nodes:
            print("No eligible node with a unique label was found. Refresh or verify a label under Jenkins Nodes.")
        page=0
        while True:
            shown=dict(zip("ABCDEFGH",nodes[page:page+8]))
            choices={}
            for key,node in shown.items():
                why="Recommended | build match" if node[0] and sum(n[0] for n in nodes)==1 else "Build match" if node[0] else "Only eligible node" if len(nodes)==1 else ""
                choices[key]=(why+" | " if why else "")+node[-1]
            if page:
                choices["P"]="Previous nodes"
            if page+8<len(nodes):
                choices["N"]="More nodes"
            choices.update({"R":"Refresh from Jenkins","M":"Enter a trusted label manually","0":"Cancel test"})
            selected=menu("Jenkins test machine | "+getattr(report,"status","")+" | machine / label / OS / availability",choices)
            if selected=="0":
                return
            if selected=="R":
                break
            if selected in ("P","N"):
                page+=8 if selected=="N" else -8
                continue
            if selected=="M":
                label=ask("Exact trusted node label (Enter cancels) > ").strip()
                if not label:
                    return
                if not re.fullmatch(LABEL,label):
                    print("Enter one simple label.")
                    continue
                return label
            return shown[selected][3]

# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Jenkins API administration. Never fetch credential secrets or run application jobs."""
from contextlib import ExitStack
import re
import xml.etree.ElementTree as ET

from build_monitor import job_name, route_for
from checkout_review import ID
from controller import Problem
from credential_repair import parent, job_remote
from terminal import ask

PAGE = "ABCDEFGH"


def clean(text):
    return "".join(ch if ch.isprintable() else " " for ch in str(text or ""))[:150]


def pick(menu,title,rows):
    if not rows:
        print("No matching entries.")
        return
    start=0
    while True:
        page=dict(zip(PAGE,rows[start:start+len(PAGE)]))
        options={k:v[0] for k,v in page.items()}
        if start:
            options["P"]="Previous page"
        if start+len(PAGE)<len(rows):
            options["N"]="Next page"
        options["0"]="Back"
        choice=menu(title,options)
        if choice=="0":
            return
        if choice in page:
            return page[choice][1]
        if choice not in ("P","N"):
            return
        start+=len(PAGE) if choice=="N" else -len(PAGE)


def approved(phrase):
    return ask("Type "+phrase+" (Enter cancels) > ",completion=phrase)==phrase


def confirm_delete(c,subject):
    answer=ask(f"Permanently delete {subject} on {c.url}? [y/N] > ")
    return answer.strip().lower() in ("y","yes")


def config(c,path):
    code,_,raw=c.request(path+"config.xml")
    if code!=200 or not raw or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise Problem("Cannot inspect configuration. Check Job/Extended Read and Job/Configure.")
    return raw


def stores(c,folder):
    result=[]
    while True:
        domain=folder+"credentials/store/"+("folder" if folder else "system")+"/domain/_/"
        rows=c.read(domain,"credentials[id,typeName,description,_class]").get("credentials")
        if not isinstance(rows,list):
            raise Problem("Missing credential metadata. Check Credentials/View.")
        for row in rows:
            key=row.get("id","")
            if not isinstance(key,str) or not re.fullmatch(ID,key):
                print("Skipped unsupported credential ID.")
                continue
            kind=clean(row.get("typeName") or row.get("_class"))
            result.append((domain,key,kind,clean(row.get("description")),job_name(folder) if folder else "global"))
        if not folder:
            return result
        folder=parent(folder)


def https(row):
    return row[2].lower() in ("username with password","username and password") or row[2].endswith(".UsernamePasswordCredentialsImpl")


def describe(row):
    return f"{row[1]} | {row[2]} | {row[4]} | {row[3]}"


def bind(c,path,raw,old,new,repo):
    if new==old or not re.fullmatch(ID,new):
        raise Problem("Select a different credential ID.")
    before=f"<credentialsId>{old}</credentialsId>".encode()
    if raw.count(before)!=1 or job_remote(raw,old)!=repo:
        raise Problem("Cannot isolate a single SCM credential. Review the job manually.")
    updated=raw.replace(before,f"<credentialsId>{new}</credentialsId>".encode(),1)
    if job_remote(updated,new)!=repo:
        raise Problem("Invalid checkout configuration.")
    print(job_name(path),repo,"|",old,"->",new,"| only this job changes. No build will run.")
    if not approved("BIND "+job_name(path)+" "+new):
        return
    matches=[r for r in stores(c,parent(path)) if r[1]==new]
    if len(matches)!=1 or not https(matches[0]):
        raise Problem("Replacement ID is ambiguous, missing or incompatible. Review the credential store.")
    if config(c,path)!=raw:
        raise Problem("Job changed during review. Reload before editing.")
    code,_,_=c.request(path+"config.xml",body=updated,mime="application/xml")
    if code!=200 or job_remote(config(c,path),new)!=repo:
        raise Problem("Save unverified. Inspect Jenkins before retrying.")
    print("Verified job binding",new,"| Keep the old credential until checkout succeeds.")
    return True


def verify_build(c,path,key,repo):
    from workflow import change
    print("Full Pipeline run | may deploy or incur charges. Check test gates first.")
    if ask(f"Review a new build of {job_name(path)} with {key}? [y/N] > ").strip().lower() not in ("y","yes"):
        print("No build requested. V reopens verification.")
        return
    if job_remote(config(c,path),key)!=repo:
        raise Problem("Checkout changed. Refresh before building.")
    return change(c,"Build",job_name(path),path,check=True)


def jobs(c,folder=""):
    rows=c.read(folder,"jobs[name,_class]").get("jobs")
    if not isinstance(rows,list):
        raise Problem("Cannot verify job list.")
    return rows


def references(c,key):
    pending=[""]
    hits=[]
    count=0
    while pending:
        folder=pending.pop()
        for item in jobs(c,folder):
            count+=1
            if count>500:
                raise Problem("Job scan limit reached. Deletion blocked.")
            name=item["name"]
            if "/" in name:
                raise Problem("Unsupported job name.")
            path=folder+route_for(name)
            kind=item.get("_class","")
            if kind.endswith(("Folder","MultiBranchProject")):
                pending.append(path)
            if not kind:
                raise Problem("Unknown item type. Deletion blocked.")
            raw=config(c,path)
            try:
                ET.fromstring(raw)
            except ET.ParseError:
                raise Problem("Incomplete job configuration. Removal blocked.") from None
            if key.encode() in raw:
                hits.append(job_name(path))
    return hits


def retire(c,folder,row):
    domain,key,_,_,scope=row
    print("Review permanent removal |",describe(row))
    print("Scanning visible job XML only. External Jenkinsfiles, shared libraries, hidden jobs and other integrations may use this ID.")
    hits=references(c,key)
    if hits:
        print("Blocked. Possible job references:",", ".join(hits))
        return
    print("No visible literal references. Verify other consumers and a recovery copy independently.")
    print("Deletion does not revoke Bitbucket keys or tokens. Recreating the secret may be impossible.")
    if not approved("DELETE CREDENTIAL "+scope+" "+key):
        return
    if not confirm_delete(c,f"credential {key} ({scope})"):
        return
    if references(c,key) or row not in stores(c,folder):
        raise Problem("Credential or references changed. Removal stopped.")
    code,_,_=c.request(domain+"credential/"+key+"/doDelete",body=b"")
    if code not in (200,204,302,303) or any(r[:2]==row[:2] for r in stores(c,folder)):
        raise Problem("Removal unverified. Check the credential store before retrying.")
    print("Verified absent from selected store",key)


def checkout(c,path,menu):
    import scm
    folder=parent(path)
    while True:
        raw=config(c,path)
        try:
            root=ET.fromstring(raw)
        except ET.ParseError:
            raise Problem("Invalid Jenkins configuration.") from None
        key=root.findtext("./definition/scm/userRemoteConfigs/hudson.plugins.git.UserRemoteConfig/credentialsId","")
        if not re.fullmatch(ID,key):
            raise Problem("Select a Pipeline with an existing checkout credential ID.")
        repo=job_remote(raw,key)
        entries=stores(c,folder)
        print("Pipeline",job_name(path),"|",repo,"| current ID",key)
        branches=root.findall("./definition/scm/branches/*/name")
        print("Branch",", ".join(clean(b.text) for b in branches) or "(unspecified)",
              "| Script",clean(root.findtext("./definition/scriptPath")) or "Jenkinsfile")
        print("HTTPS checkout requires Username with password. SSH keys are separate.")
        print("* = configured ID | ID | type | store | description")
        if sum(r[1]==key for r in entries)!=1:
            print("Current ID missing or duplicated in visible stores. Verify folder inheritance.")
        if any(r[1]==key and not https(r) for r in entries):
            print("Current ID has an incompatible or unrecognized type. Verify Username with password.")
        labels=[r[3] for r in entries if r[3]]
        if len(labels)!=len(set(labels)):
            print("Duplicate descriptions detected. Select by ID and store. A matching label does not verify access.")
        for row in entries:
            print("*" if row[1]==key else " ",describe(row))
        action=menu("Checkout | "+job_name(path)+" | "+key,{
            "V":"Verify current binding | review and track a full build",
            "B":"Bind an existing HTTPS credential by ID",
            "C":"Create a new checkout credential and review switching this job",
            "D":"Review one credential for permanent removal",
            "0":"Back"})
        if action=="V":
            verify_build(c,path,key,repo)
            continue
        if action not in ("B","C","D"):
            return
        if action=="D":
            row=pick(menu,"Credential cleanup | select ID and scope",[(describe(r),r) for r in entries])
            if row:
                if row[1]==key:
                    print("This job currently uses that ID. Switch and verify first.")
                else:
                    retire(c,folder,row)
            continue
        if action=="C":
            default=("git-"+repo.split("/")[-1].removesuffix(".git")+"-"+job_name(path).split("/")[-1])[:110]
            new=ask(f"Jenkins credential ID (can match the Bitbucket token name, never the secret) [{default}] (! cancels) > ") or default
            if new=="!":
                continue
            if not re.fullmatch(ID,new) or any(r[1]==new for r in entries):
                raise Problem("Choose a unique ID. Existing credentials are preserved.")
            print("Choose where you created the token. Git read access will be checked before storage.")
            scm.store_credential(c,folder,repo,new,check_read=True)
        else:
            compatible=[r for r in entries if https(r) and r[1]!=key and sum(x[1]==r[1] for x in entries)==1]
            new=pick(menu,"Choose an unambiguous HTTPS ID",[(describe(r),r[1]) for r in compatible])
            if not new:
                continue
        if action=="C" and [r[1] for r in stores(c,folder) if r[1]==new]!=[new]:
            raise Problem("Cannot verify unique ID after storage.")
        if bind(c,path,raw,key,new,repo) is True:
            verify_build(c,path,new,repo)


def snapshot(c,name):
    path=route_for(name)
    data=c.read(path,"fullName,_class,inQueue,builds[number,building],lastBuild[number,result,timestamp]")
    if data.get("fullName")!=name or data.get("_class") not in (
            "org.jenkinsci.plugins.workflow.job.WorkflowJob","hudson.model.FreeStyleProject"):
        raise Problem("Only individual Pipeline and freestyle jobs can be removed.")
    runs=data.get("builds")
    if "lastBuild" not in data or (data["lastBuild"] and not data["lastBuild"].get("result")):
        raise Problem("Latest build incomplete or unavailable.")
    if data.get("inQueue") is not False or not isinstance(runs,list) or any(
            r.get("building") is not False for r in runs):
        raise Problem("Job queued, running or status incomplete. Nothing deleted.")
    return data,config(c,path)


def remove_job(c,name):
    path=route_for(name)
    data,raw=snapshot(c,name)
    last=data.get("lastBuild") or {}
    print(c.url,"|",name,"|",data["_class"],"| Last build",last.get("number","none"),clean(last.get("result")))
    print("Permanent deletion includes configuration, history and artifacts. Check dependencies and backups first.")
    if not confirm_delete(c,"job "+name):
        return False
    if snapshot(c,name)!=(data,raw):
        raise Problem("Job changed. Review again.")
    code,_,_=c.request(path+"doDelete",body=b"")
    if code not in (200,204,302,303) or any(r["name"]==name.split("/")[-1] for r in jobs(c,parent(path))):
        raise Problem("Deletion unverified. Inspect Jenkins before retrying.")
    print("Verified absent from Jenkins job list",name)
    return True


def administration(client,menu,key,path=None):
    from guided_build import browse
    from requirements_check import secure_job_client
    if not client or not client.auth:
        raise Problem("Sign in to the Jenkins API first.")
    with ExitStack() as scope:
        c=secure_job_client(client,scope,"Jenkins API administration")
        if not c:
            return False
        if key=="D" and path:
            return remove_job(c,job_name(path))
        if key=="C":
            if not path:
                name=browse(c,menu)
                if not name:
                    return
                path=route_for(name)
            return checkout(c,path,menu)
        while True:
            rows=[("Review "+j["name"],j["name"]) for j in jobs(c)
                  if j["name"].startswith("cli-probe-") and "/" not in j["name"]]
            name=pick(menu,"Job cleanup | review one job",rows+[("Browse folders or type a job name","/")])
            if not name:
                return
            if name=="/":
                name=browse(c,menu)
            if name:
                remove_job(c,name)

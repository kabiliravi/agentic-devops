"""Generate editable, uncompressed diagrams.net pages from the workflow inventory."""
from pathlib import Path
import xml.etree.ElementTree as ET
import json

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT/".agents/skills"
DATA = json.loads((ROOT/"docs/workflows.json").read_text("utf8"))
POSITIONS = [(44,164),(518,164),(992,164),(992,405),(518,405),(44,405)]


def page(book, key, title, steps, section):
    diagram = ET.SubElement(book, "diagram", id=key, name=title)
    model = ET.SubElement(diagram, "mxGraphModel", pageWidth="1440", pageHeight="740", grid="0", background="#F4F7FB")
    root = ET.SubElement(model,"root")
    ET.SubElement(root,"mxCell",id="0")
    ET.SubElement(root,"mxCell",id="1",parent="0")

    def box(name,x,y,w,h,text,fill,color,font,bold=True,align="left"):
        style = (f"rounded=0;whiteSpace=wrap;html=0;strokeColor=none;fillColor={fill};"
                 f"fontColor={color};fontSize={font};fontStyle={int(bold)};fontFamily=Arial;"
                 f"align={align};verticalAlign=middle;spacingLeft={14 if align=='left' else 0};")
        cell=ET.SubElement(root,"mxCell",id=name,vertex="1",parent="1",value=text,style=style)
        ET.SubElement(cell,"mxGeometry",x=str(x),y=str(y),width=str(w),height=str(h),**{"as":"geometry"})

    navy, teal = "#132B46", "#006D6A"
    box("heading",0,0,1440,124,"",navy,"#FFFFFF",18)
    box("category",30,13,1370,32,section.upper(),"none","#77E2CF",19)
    box("title",30,44,1370,65,title,"none","#FFFFFF",37)
    for i,((x,y),step) in enumerate(zip(POSITIONS,steps,strict=True)):
        color = ("#305899", "#305899", "#305899", "#714CA5", teal, teal)[i]
        box("node"+str(i),x,y,404,167,"","#FFFFFF",navy,16)
        box("bar"+str(i),x,y,404,6,"",color,navy,16)
        box("label"+str(i),x+7,y+14,380,37,f"0{i+1}   /   "+["START","CHECK","PREPARE","PROCESS","VERIFY","REVIEW"][i],"none",color,18)
        box("body"+str(i),x+7,y+51,380,106,step,"none",navy,25)
        if i:
            ports = ("1;exitY=0.5;entryX=0;entryY=0.5" if i<3 else
                     "0.5;exitY=1;entryX=0.5;entryY=0" if i==3 else "0;exitY=0.5;entryX=1;entryY=0.5")
            edge=ET.SubElement(root,"mxCell",id="edge"+str(i),parent="1",edge="1",source="node"+str(i-1),
                target="node"+str(i),style="strokeColor=#52697D;strokeWidth=4;endArrow=block;endSize=10;exitX="+ports+";")
            ET.SubElement(edge,"mxGeometry",relative="1",**{"as":"geometry"})
    box("review",44,616,1352,83,steps_note[key],"#DBF1EF",teal,21,False)


def save(book,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    ET.indent(book)
    ET.ElementTree(book).write(dest,encoding="utf-8",xml_declaration=True)


steps_note = {k:row[-1] for k,row in DATA.items()}
if __name__=="__main__":
    book=ET.Element("mxfile",host="app.diagrams.net")
    for key in DATA["platform"]:
        title,*steps,note=DATA[key]
        page(book,key,title,steps,"AI platform   /   "+key)
    save(book,ROOT/"docs/diagrams/platform.drawio")
    for guide in SKILLS.rglob("SKILL.md"):
        key=guide.parent.name
        if key not in DATA:
            DATA[key]=[key, "Select target","Review prerequisites","Inspect current state",
                       "Preview planned work","Confirm authorization","Verify results","Customize docs/workflows.json for this skill."]
            steps_note[key]=DATA[key][-1]
        title,*steps,note=DATA[key]
        book=ET.Element("mxfile",host="app.diagrams.net")
        page(book,key,title,steps,guide.parent.parent.name+"   /   "+key)
        save(book,guide.parent/"assets/workflow.drawio")

    for folder, title, steps, footer in [
        ("onprem/linux-server-admin","Prepare SSH access for a Linux account",[
            "Choose E on the workstation. Enter host, port and account.",
            "Verify the host fingerprint against trusted inventory.",
            "Generate an Ed25519 pair or select an existing private key.",
            "Install only the public key in the destination authorized_keys.",
            "Use the selected key to check account and hostname over SSH.",
            "Reuse the private key path in Jenkins. Never commit it."],
            "Same account requires no sudo. A separate operator needs permission to act as the destination user."),
        ("cicd/jenkins","Verify Jenkins SSH access without deploying",[
            "Choose J and inspect the exact job and Pipeline revision.",
            "Confirm destination, port, credential ID and folder scope.",
            "Use an existing key or authorize a new public key on Linux.",
            "Test SSH and approve storage of the private key as a Secret file.",
            "Choose N separately. Pin trusted host keys and test SSH and SCP.",
            "Check the probe result. Resolve failing tests before release."],
            "The probe uses a temporary marker on a trusted agent or container. No application deployment is triggered.")]:
        key = folder.split("/")[-1]+"-ssh"
        steps_note[key] = footer
        book = ET.Element("mxfile",host="app.diagrams.net")
        page(book,key,title,steps,folder.replace("/"," / "))
        save(book,SKILLS/folder/"assets/ssh-access.drawio")

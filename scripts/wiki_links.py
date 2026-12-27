"""Print, or update only the managed links block of an initialized GitHub wiki."""
import argparse
from pathlib import Path
import re
import subprocess
import json
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- skill-links:start -->", "<!-- skill-links:end -->"


def links(repo):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("Expected owner/repository")
    github = "https://github.com/"+repo+"/blob/main/"
    data = json.loads((ROOT/"docs/workflows.json").read_text("utf8"))
    rows = [START, "## Skill guides", "", f"[Start here]({github}README.md) | [AI platform and learning guide]({github}docs/README.md)", ""]
    rows += [f"[AI provider keys and menu help]({github}.agents/skills/common/README.md)", ""]
    category = ""
    for skill in sorted((ROOT/".agents/skills").rglob("SKILL.md")):
        path = skill.with_name("README.md")
        if path.resolve() != path or not path.is_file():
            raise ValueError("Missing or linked README: "+str(path))
        group = skill.parent.parent.relative_to(ROOT/".agents/skills").as_posix()
        if group != category:
            rows += ["", "### "+group, ""]
            category = group
        url = github+quote(path.relative_to(ROOT).as_posix())
        image = url.rsplit("/",1)[0]+"/assets/workflow.png"
        suffix=f" | [Diagram]({image})" if (skill.parent/"assets/workflow.png").is_file() else ""
        rows += [f"- [{skill.parent.name}]({url})"+suffix]
    rows += ["", "### AI architecture", ""]
    for key in data["platform"]:
        rows.append(f"- [{data[key][0]}]({github}docs/README.md#{key}) | [Diagram]({github}docs/diagrams/{key}.png)")
    return "\n".join(rows+["", END])


def merge(old, block):
    if START not in old and END not in old:
        return (old.rstrip()+"\n\n" if old.strip() else "")+block+"\n"
    if old.count(START)!=1 or old.count(END)!=1 or old.index(START)>old.index(END):
        raise ValueError("Review existing wiki markers")
    return old.split(START)[0]+block+old.split(END)[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--wiki", type=Path, help="Local clone of the separate .wiki.git repository")
    args = parser.parse_args()
    block = links(args.repo)
    if not args.wiki:
        print(block)
        return
    wiki = args.wiki.resolve(strict=True)
    if wiki == ROOT or not (wiki/".git").is_dir():
        raise ValueError("Choose a separate wiki clone")
    remote = subprocess.check_output(["git","-C",str(wiki),"remote","get-url","origin"],text=True).strip()
    if remote not in [prefix+args.repo+".wiki.git" for prefix in ("https://github.com/","git@github.com:")]:
        raise ValueError("Wrong wiki origin")
    path = wiki/"Home.md"
    if path.is_symlink() or (not path.exists() and list(wiki.glob("Home.*"))):
        raise ValueError("Review the wiki Home page format first")
    new = merge(path.read_text("utf8") if path.exists() else "",block)
    path.write_text(new,encoding="utf8",newline="\n")


if __name__ == "__main__":
    main()

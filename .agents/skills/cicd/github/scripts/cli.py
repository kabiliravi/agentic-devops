# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from github_tools import launch
from operations import require, field, location, read, document, run, output, data, count_rows
from runtime import UI

from pathlib import Path
import re
import sys
import os


def first(ui):
    base = location(ui,'GitHub repository')/'.github/workflows'
    files = sorted([*base.glob('*.yml'),*base.glob('*.yaml')])
    require(files,'No workflow files found in .github/workflows.')
    texts = [read(p) for p in files]
    uses = re.findall(r'(?m)^\s*-?\s*uses:\s*([^\s#]+)', '\n'.join(texts))
    floating = sum('@' in v and not re.search(r'@[a-fA-F0-9]{40}$',v) for v in uses)
    return [f'Workflows: {len(files)}', f'Action references to review for immutable pins: {floating}',
            'Files mentioning pull_request_target: '+str(sum('pull_request_target' in t for t in texts)),
            'Files without an explicit permissions key: '+str(sum('permissions:' not in t for t in texts)),
            'Text checks only. Review reusable workflows separately.']


def saved_repositories(ui):
    import json
    from urllib.parse import urlsplit

    path = ui.home.parent / 'git-operations' / 'defaults.json'
    print('Source: Git Operations history on this host and account. Use H at the provider menu to browse or import folders.')
    print('Recorded locations only. Open Git > H to select and verify a checkout.')
    if not path.is_file():
        print('No saved repositories.')
        return []
    rows = json.loads(path.read_text('utf8')).get('repos', [])
    if not rows:
        print('No saved repositories.')
    for index, (url, local) in enumerate(rows, 1):
        # Show only well-formed saved addresses, never embedded credentials or query strings.
        parsed = urlsplit(url)
        safe = (re.fullmatch(r'git@[\w.-]+:[\w./-]+',url) or
                (parsed.scheme in ('https','ssh','git') and parsed.hostname and
                 not parsed.password and parsed.username in (None,'git') and
                 re.fullmatch(r'(?:git@)?[\w.-]+(?::\d+)?',parsed.netloc) and
                 re.fullmatch(r'/[\w./-]+',parsed.path) and not parsed.query and not parsed.fragment))
        if safe and url.isprintable() and (not local or local.isprintable()):
            print(f'{index}. Saved remote URL: {url}')
            print('   Checkout:', local or 'URL only, no local path saved')
        else:
            print(f'{index}. Invalid or sensitive history entry hidden.')
    return []


def second(ui):
    from scaffold_repo import ARCHETYPES
    helper = str(Path(__file__).with_name('scaffold_repo.py'))
    keys = dict(zip('123456789ACDEHJKLMNPQSTUWY', ARCHETYPES))
    rows = [(key, '>', name+' | '+ARCHETYPES[name]['summary']) for key,name in keys.items()]
    choice = ui.menu('Built-in project templates | No repositories scanned | No remotes',
                     rows + [('B','<','Back')])
    if choice == 'B':
        return []
    kind = keys[choice]
    print('Selected template:', kind, '| Creates local files only. No GitHub lookup.')
    owner = field(ui,'GitHub username or organization for the new project',r'[a-zA-Z0-9][a-zA-Z0-9-]{0,38}')
    name = field(ui,'New repository name (example: demo-api)',r'[a-z][a-z0-9-]{0,62}')
    print(f'Proposed URL only: https://github.com/{owner}/{name}.git (not checked or created)')
    purpose = field(ui,'Short public purpose',r'[a-zA-Z0-9][a-zA-Z0-9 ,.-]{0,160}')
    args = [sys.executable,'-B',helper,'--name',name,'--owner',owner,'--purpose',purpose,'--archetype',kind]
    print(output(*args,'--dry-run'))
    parent = location(ui,'Parent directory for optional creation (Enter cancels)')
    dest = parent/name
    require(not dest.exists() and not dest.is_symlink(),'Choose a new destination.')
    print('Create a local scaffold only:',dest)
    if ui.ask('Type CREATE or Enter to cancel') != 'CREATE':
        return ['Preview only. No files written.']
    ui.event('create_pending')
    dest.mkdir()
    output(*args,'--out',str(dest))
    require((dest/'README.md').is_file(),'Inspect the incomplete scaffold before retrying.')
    ui.event('created')
    return ['Local README verified. No remote repository created.']


def wiki(ui):
    import wiki_cli
    choice = ui.menu("GitHub wiki", [("A", ">", "Inventory pages and assets"),
                                     ("B", ">", "Check index drift"),
                                     ("H", ">", "Review affected pages since last checkpoint"),
                                     ("S", ">", "Check wiki links and page mapping"),
                                     ("U", ">", "Preview or publish wiki changes"),
                                     ("P", ">", "Review setup and publishing steps")])
    if choice == "U":
        return publish(ui, wiki=True)
    if choice in ("H", "S"):
        root, pages, _ = wiki_cli.inspect(ui)
        if choice == "H":
            report = data(sys.executable, "-B", str(Path(__file__).with_name("wiki_changes.py")),
                          "--repo-dir", str(root), "--json")
            return [f"Affected pages: {len(report['pages'])}. Unmapped files: {len(report['unmapped'])}.",
                    *[ascii(row["page"]) + " | " + ascii(row["action"]) for row in report["pages"][:50]]]
        output(sys.executable, "-B", str(Path(__file__).with_name("wiki_sync.py")),
               "--repo-dir", str(root), "--list")
        return [f"Mapping check completed for {len(pages)} pages. No publication requested."]
    if choice == "P":
        guide = Path(__file__).resolve().parents[1]/"wiki-SKILL.md"
        if guide.is_file():
            from runtime import ui as console
            if console.VT:
                with console.screen():
                    console.reader("Wiki setup and publishing", read(guide).splitlines(), console.key)
            else:
                print(read(guide))
        return ["See wiki-SKILL.md for initialization, sync and publication. No wiki files changed."]
    return (wiki_cli.first if choice == "A" else wiki_cli.second)(ui)


def gitlab(ui):
    import gitlab_cli
    choice = ui.menu("GitLab CI", [("A", ">", "Review pipeline triggers and templates"),
                                    ("B", ">", "Check deployment safeguards"),
                                    ("E", ">", "GitLab.com REST API")])
    if choice == "E":
        return explorer(ui, gitlab=True)
    return (gitlab_cli.first if choice == "A" else gitlab_cli.second)(ui)


def repository_tools(ui):
    owner = field(ui, "Owner", r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}")
    name = field(ui, "Repository slug", r"[a-z][a-z0-9-]{0,62}")
    scripts = Path(__file__).resolve().parent
    require((scripts/"check_owner.sh").is_file(), "Run these Bash helpers from a complete local installation.")
    print("Read-only checks using the GitHub CLI account on this machine.")
    status, _ = run("bash", str(scripts/"check_owner.sh"), owner, allowed=(0, 2))
    if status:
        return ["Owner permissions could not be verified. Inspect gh auth status."]
    _, result = run("bash", str(scripts/"check_names.sh"), owner, name, allowed=(0, 1))
    return ["Owner check passed.", *[ascii(line) for line in result.splitlines()[:8]]]


def publish(ui, wiki=False):
    script = Path(__file__).with_name("publish_wiki.sh" if wiki else "create_repo.sh")
    require(script.is_file() and script.resolve() == script, "Use a full local installation for publishing.")
    require(not os.getenv("SKILL_REMOTE_STAGE"), "Open a trusted checkout to publish.")
    require(os.getenv("GH_HOST", "github.com") == "github.com", "Use GitHub.com for this operation.")
    if ui.data.get("pending"):
        print("Previous publication unresolved. Inspect local Git status and GitHub before retrying.")
        if ui.ask("Type REVIEWED after reconciling both destinations") == "REVIEWED":
            ui.remember("pending", "")
        return
    owner = field(ui, "Owner", r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
    name = field(ui, "Repository slug", r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}")
    slug = owner + "/" + name
    root = location(ui, "Reviewed wiki checkout" if wiki else "New scaffold directory")
    print("Source", ascii(str(root)), "| GitHub target", slug)
    args = ["bash", script.as_posix(), "--owner", owner]
    if wiki:
        origin = output("git", "-C", str(root), "remote", "get-url", "origin")
        require(origin.removesuffix(".git") in ("https://github.com/" + slug, "git@github.com:" + slug),
                "Use a matching GitHub origin and a clean checkout.")
        require(not output("git", "-C", str(root), "status", "--porcelain"), "Review and commit source changes first.")
        args += ["--repo", name, "--repo-dir", root.as_posix()]
    else:
        require(not (root/".git").exists() and not (root/".git").is_symlink(),
                "Select a new scaffold without a Git repository.")
        require(not any(item.is_symlink() for item in root.rglob("*")), "Check linked scaffold files.")
        account = output("gh", "api", "user", "--jq", ".login")
        require(re.fullmatch(r"[a-zA-Z0-9_-]+", account), "Cannot verify gh login.")
        print("GitHub CLI account", account)
        visibility = field(ui, "Visibility", r"private|public|internal", default="private")
        args += ["--name", name, "--source", root.as_posix(), "--visibility", visibility]
    print("Preview only. Requires Git credentials for wiki or a signed-in GitHub CLI for creation.")
    preview = output(*args)
    for line in preview.splitlines():
        if "description:" not in line:
            print(ascii(line)[:240])
    if "Preview only." not in preview:
        return ["No changes requested."]
    print("Publishing may expose files, replace wiki pages, trigger paid Actions or initialize local Git.")
    print("Verify account, file contents, visibility, backups and tested recovery. Disclosure cannot be undone.")
    phrase = ("PUBLISH WIKI " if wiki else "CREATE REPO ") + slug
    if ui.ask("Type " + phrase + " to continue") != phrase:
        return ["Cancelled before publication."]
    require(output(*args) == preview, "Plan changed. Review again.")
    ui.remember("pending", "wiki" if wiki else "repository")
    ui.event("publish_pending")
    output(*args, "--yes")
    if wiki:
        check = output(*args)
        require("already up to date" in check, "Wiki result uncertain. Check the remote history.")
    else:
        check = data("gh", "repo", "view", slug, "--json", "nameWithOwner,visibility")
        require(check["nameWithOwner"].lower() == slug.lower() and check["visibility"].lower() == visibility,
                "Check repository ownership and visibility.")
    ui.remember("pending", "")
    ui.event("publish_verified")
    return ["Verified publication for " + slug]


def product_admin(ui):
    from product_github import admin
    admin(ui)
    return []


def explorer(ui, gitlab=False):
    from forge_api import browse
    browse(ui, gitlab)


if __name__ == '__main__':
    from feedback import wizard
    launch(__file__, {"A": ("Review workflow permissions and triggers", first),
                      "B": ("Choose a built-in project template (local preview)", second),
                      "O": ("Show saved Git Operations repositories and remote URLs", saved_repositories),
                      "U": ("Preview or publish a new scaffold to GitHub", publish),
                      "N": ("Check owner permissions and repository name", repository_tools),
                      "M": ("Manage GitHub MVP from product.json", product_admin),
                      "I": ("Feedback to issue wizard", wizard),
                      "W": ("GitHub wiki", wiki), "E": ("GitHub REST API", explorer),
                      "L": ("GitLab CI and API", gitlab)})

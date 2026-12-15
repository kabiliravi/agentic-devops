"""Interactive repository operations. No external writes without separate approval."""
import os
import subprocess
from pathlib import Path

from backup_prompts import choose, confirm
from setup_tools import locate, setup
import navigation as nav
from console_ui import say as print, ask as input

HTTPS = "https://github.com/kabiliravi/agentic-devops.git"
SSH = "git@github.com:kabiliravi/agentic-devops.git"
SKILL = Path("skills/onprem/virtualbox-operations")


def git(root, *args, output=False):
    result = subprocess.run([locate("git"), "-C", str(root), *args], check=True,
                            stdout=subprocess.PIPE if output else None, text=True)
    return result.stdout.strip() if output else None


def discover():
    root = Path(__file__).resolve().parents[4]
    return root if (root / ".git").exists() and (root / SKILL).is_dir() else None


def review(root):
    print("Working tree", root)
    git(root, "status", "--short", "--branch")
    git(root, "diff", "--stat")
    git(root, "diff", "--cached", "--stat")
    git(root, "diff", "--check")
    git(root, "diff", "--cached", "--check")


def origin(root):
    for options in ((), ("--push",)):
        remote = git(root, "remote", "get-url", *options, "--all", "origin", output=True)
        if remote not in (HTTPS, SSH):
            raise ValueError("Unexpected or multiple origin URLs. Review repository settings separately.")
    branch = git(root, "symbolic-ref", "--short", "HEAD", output=True)
    if branch != "main":
        raise ValueError("Only the main checkout supports guided synchronization.")


def clone():
    destination = Path.home() / "agentic-devops"
    if os.path.lexists(destination):
        raise ValueError("Destination exists. Launch the existing checkout or choose another account.")
    url = [HTTPS, SSH][choose("Clone using", ["HTTPS", "SSH with existing trusted GitHub key"])]
    print("Clone", url, "to", destination)
    if not confirm("Type CLONE to download: ", "CLONE"):
        return None
    git(Path.home(), "clone", "--", url, str(destination))
    if not (destination / SKILL / "start.sh").is_file():
        print("The downloaded revision lacks the renamed launcher. Continue with this package.")
    return destination


def publish(root):
    origin(root)
    review(root)
    paths = [SKILL.as_posix(), "README.md", "skills/onprem/virtualbox-autostart/SKILL.md",
             "articles/medium/why-i-cut-a-debian-vm-from-eight-vcpus-to-two.md",
             ".github/workflows/virtualbox-portable.yml"]
    old = "skills/onprem/virtualbox-debian"
    if git(root, "ls-tree", "HEAD", "--", old, output=True):
        paths.append(old)
    paths = [p for p in paths if (root / p).exists() or git(root, "ls-files", "--", p, output=True)
             or git(root, "ls-tree", "HEAD", "--", p, output=True)]
    staged = git(root, "diff", "--cached", "--name-only", "--no-renames", output=True).splitlines()
    if any(not any(p == path or p.startswith(path + "/") for path in paths) for p in staged):
        raise ValueError("Unrelated staged changes. No staging or publication performed.")
    if staged:
        print("Existing scoped staging detected. Review the listed changes before staging again.")
    pending = git(root, "status", "--porcelain", "--untracked-files=all", "--", *paths, output=True)
    if pending:
        print("Only these paths are proposed. Confirm no secrets, private logs or unrelated work.")
        print(pending)
        if not confirm("Type STAGE to add the listed changes: ", "STAGE"):
            return
        git(root, "add", "-A", "--", *paths)
        git(root, "diff", "--cached", "--check")
        git(root, "diff", "--cached", "--stat")
        if not confirm("Type COMMIT for a local commit. Enter leaves files staged: ", "COMMIT"):
            return
        git(root, "commit", "-m", "feat(virtualbox): add portable role menus, guided setup and recovery")
    origin(root)
    if not confirm("Type FETCH to refresh origin/main before reviewing publication: ", "FETCH"):
        return
    git(root, "fetch", "origin", "main")
    git(root, "merge-base", "--is-ancestor", "origin/main", "HEAD")
    commits = git(root, "log", "--oneline", "origin/main..HEAD", output=True)
    if not commits:
        print("No unpushed commits.")
        return
    print("Proposed commits to GitHub main on", HTTPS, "\n" + commits)
    git(root, "diff", "--stat", "origin/main..HEAD")
    sha = git(root, "rev-parse", "HEAD", output=True)
    if confirm("Type PUSH MAIN to publish these commits to GitHub: ", "PUSH MAIN"):
        origin(root)
        git(root, "push", "origin", sha + ":refs/heads/main")
        git(root, "status", "--short", "--branch")


def panel():
    if not locate("git") and not setup("git"):
        return
    root = discover()
    while True:
        print("\nRepository menu")
        print("1 Clone to your home directory", icon="📥")
        print("2 Check status and whitespace", icon="🔍")
        print("3 Update clean checkout (fast-forward only)", icon="🔄")
        print("4 Review, commit and optionally publish", icon="📤")
        print("0 Back", icon="🔙")
        choice = nav.read("Repository action: ")
        if choice in ("", "0"):
            return
        if choice == "1":
            root = clone() or root
        elif root is None:
            print("No repository here. Use Clone or run the launcher from a Git checkout.")
        elif choice == "2":
            review(root)
        elif choice == "3":
            origin(root)
            if git(root, "status", "--porcelain", output=True):
                raise ValueError("Working tree is not clean. Update skipped.")
            if confirm("Type UPDATE to fast-forward main and exit: ", "UPDATE"):
                git(root, "pull", "--ff-only", "origin", "main")
                print("Updated. Relaunch the checkout to use the new code.")
                raise SystemExit(0)
        elif choice == "4":
            publish(root)

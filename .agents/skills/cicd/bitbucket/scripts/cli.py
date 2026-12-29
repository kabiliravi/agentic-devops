# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Interactive Bitbucket Cloud repository access management."""
from pathlib import Path
import sys

from runtime import UI, Jump
from preflight import REQUIRED, discover
import bitbucket_cloud as api
from rest_explorer import launch

HERE = Path(__file__).resolve().parent


def jenkins(ui):
    sibling = HERE.parents[1]/"jenkins/scripts"
    if not (sibling/"bitbucket_link.py").is_file() or sibling.resolve() != sibling:
        raise api.KeyProblem("Install the Jenkins skill alongside Bitbucket to use this integration.")
    if sys.version_info < (3, 11):
        raise api.KeyProblem("Jenkins requires Python 3.11+.")
    if str(sibling) not in sys.path:
        sys.path.insert(0, str(sibling))
    from controller import Problem
    from bitbucket_link import link
    try:
        link(ui=ui)
    except Problem as exc:
        print("Jenkins link stopped |", exc)


def main():
    ui = UI("bitbucket")
    ui.api = lambda: launch(ui)
    if sys.argv[1:] == ["--api"]:
        launch(ui)
        return
    while True:
        try:
            if ui.data.get("pending"):
                print("Previous change pending. Use J with the same target or L to inspect existing keys.")
            if ui.data.get("rest_pending"):
                print("Unresolved REST write. Choose E to inspect and reconcile before clearing defaults.")
            choice = ui.workflow("Bitbucket Cloud / Repository access", [
                ("E", ">", "Bitbucket REST API explorer / scoped API token"),
                ("J", ">", "SSH to Jenkins, generate host key pair and link Bitbucket"),
                ("L", ">", "List repository SSH key fingerprints"),
                ("A", ">", "Register an existing Ed25519 public key file"),
                ("D", ">", "Check local prerequisites"),
                ("P", ">", "Setup and recovery guide")])
            if choice == "E":
                launch(ui)
            elif choice == "J":
                jenkins(ui)
            elif choice == "D":
                ui.prerequisites(REQUIRED, discover())
            elif choice == "P":
                print((HERE.parent/"references/plan.md").read_text("utf8"))
            elif choice == "L":
                rows = api.login(ui).keys()
                print(len(rows), "repository access keys")
                for row in rows:
                    print(ascii(row["label"]), api.fingerprint(row["key"]) if
                          row["key"].startswith("ssh-ed25519 ") else "Other key type")
            elif choice == "A":
                path = Path(ui.ask("OpenSSH .pub file").strip('"')).expanduser()
                if path.suffix != ".pub" or not path.is_file() or path.stat().st_size > 4096:
                    raise api.KeyProblem("Choose a small public .pub file.")
                public = path.read_text("ascii").strip()
                print("Public fingerprint", api.fingerprint(public))
                label = api.label_for(ui)
                api.publish(ui, api.login(ui), label, public)
        except Jump:
            continue
        except api.KeyProblem as exc:
            print("Stopped |", exc)
        except (OSError, ValueError, TypeError, KeyError):
            print("Check input, local files and API access. Review keys before retrying.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("Interrupted. Review existing entries before retrying.")

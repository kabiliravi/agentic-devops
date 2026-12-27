#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Scaffold a new repository folder structure and README from a purpose.

Local only: writes files into an empty or new directory and never touches
GitHub. Pick a built-in archetype or pass a custom JSON spec.

Examples:
  scaffold_repo.py --list
  scaffold_repo.py --name payments-api --owner acme \\
      --purpose "REST API for card payments" --archetype python-service \\
      --out ./payments-api --dry-run
  scaffold_repo.py --name lab-infra --owner acme --purpose "..." \\
      --spec custom.json --out ./lab-infra
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

# Actions pinned to the same reviewed SHAs as this repository's own workflow.
CHECKOUT = "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2"
SETUP_PYTHON = "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0"
SETUP_NODE = "actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 # v4.4.0"

COMMON_GITIGNORE = [
    "# OS and editor files",
    ".DS_Store",
    "Thumbs.db",
    ".idea/",
    ".vscode/*",
    "!.vscode/extensions.json",
    "*.swp",
    "",
    "# Local secrets and environment files",
    ".env",
    ".env.*",
    "!.env.example",
    "*.pem",
    "*.key",
]

PYTHON_CI = f"""name: CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: {CHECKOUT}
        with:
          persist-credentials: false
      - uses: {SETUP_PYTHON}
        with:
          python-version: "3.12"
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          if [ -f requirements-dev.txt ]; then pip install -r requirements-dev.txt; fi
          if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
      - name: Run tests
        run: |
          if [ -d tests ] && python -c "import pytest" 2>/dev/null; then python -m pytest; else echo "No tests yet"; fi
"""

NODE_CI = f"""name: CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: {CHECKOUT}
        with:
          persist-credentials: false
      - uses: {SETUP_NODE}
        with:
          node-version: "22"
      - name: Install and test
        run: |
          if [ -f package-lock.json ]; then npm ci; else echo "No lockfile yet; run npm install locally and commit package-lock.json"; exit 0; fi
          npm test --if-present
"""

GENERIC_CI = f"""name: CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: {CHECKOUT}
        with:
          persist-credentials: false
      - name: Run project checks
        run: |
          if [ -x scripts/ci.sh ]; then scripts/ci.sh; else echo "Add scripts/ci.sh with your build and test commands"; fi
"""

ARCHETYPES = {
    "generic": {
        "summary": "Any project: source, docs, scripts and tests",
        "directories": {
            "src": "Source code",
            "docs": "Project documentation",
            "scripts": "Helper and CI scripts (`scripts/ci.sh` runs in CI)",
            "tests": "Automated tests",
        },
        "files": {".github/workflows/ci.yml": GENERIC_CI},
        "getting_started": ["git clone https://github.com/{{owner}}/{{name}}.git", "cd {{name}}"],
        "gitignore": [],
    },
    "python-service": {
        "summary": "Python application, API or CLI with pytest",
        "directories": {
            "src/{{module}}": "Application package",
            "tests": "pytest test suite",
            "docs": "Design notes and API documentation",
            "scripts": "Developer and operational scripts",
        },
        "files": {
            "src/{{module}}/__init__.py": '"""{{purpose}}"""\n',
            "tests/test_smoke.py": "def test_smoke():\n    assert True\n",
            "requirements.txt": "",
            "requirements-dev.txt": "pytest\n",
            "pyproject.toml": (
                "[project]\nname = \"{{name}}\"\nversion = \"0.1.0\"\n"
                "description = \"{{description}}\"\nrequires-python = \">=3.10\"\n\n"
                "[tool.pytest.ini_options]\npythonpath = [\"src\"]\ntestpaths = [\"tests\"]\n"
            ),
            ".github/workflows/ci.yml": PYTHON_CI,
        },
        "getting_started": [
            "python -m venv .venv && . .venv/bin/activate",
            "pip install -r requirements-dev.txt",
            "python -m pytest",
        ],
        "gitignore": ["", "# Python", "__pycache__/", "*.py[cod]", ".venv/", "dist/", "build/", "*.egg-info/", ".pytest_cache/", ".coverage"],
    },
    "node-service": {
        "summary": "Node.js / TypeScript service or tool",
        "directories": {
            "src": "Application source",
            "test": "Automated tests",
            "docs": "Documentation",
            "scripts": "Developer scripts",
        },
        "files": {
            "package.json": json.dumps(
                {
                    "name": "{{name}}",
                    "version": "0.1.0",
                    "description": "{{description}}",
                    "private": True,
                    "scripts": {"test": "node --test test/"},
                },
                indent=2,
            )
            + "\n",
            "src/index.js": "// {{purpose}}\n",
            "test/smoke.test.js": "const test = require('node:test');\nconst assert = require('node:assert');\n\ntest('smoke', () => assert.ok(true));\n",
            ".github/workflows/ci.yml": NODE_CI,
        },
        "getting_started": ["npm install", "npm test"],
        "gitignore": ["", "# Node", "node_modules/", "dist/", "coverage/", "npm-debug.log*"],
    },
    "terraform-module": {
        "summary": "Reusable Terraform/OpenTofu module with examples",
        "directories": {
            "examples/basic": "Minimal working example that calls the module",
            "modules": "Optional nested submodules",
            "tests": "terraform test / Terratest files",
        },
        "files": {
            "main.tf": "# {{purpose}}\n",
            "variables.tf": "",
            "outputs.tf": "",
            "versions.tf": 'terraform {\n  required_version = ">= 1.6"\n}\n',
            "examples/basic/main.tf": 'module "this" {\n  source = "../.."\n}\n',
        },
        "getting_started": ["terraform init", "terraform fmt -check -recursive", "terraform validate"],
        "gitignore": ["", "# Terraform", ".terraform/", "*.tfstate", "*.tfstate.*", "*.tfvars", "!*.tfvars.example", "crash.log", ".terraform.lock.hcl.bak"],
    },
    "terraform-live": {
        "summary": "Infrastructure-as-code for environments (dev/staging/prod) with shared modules",
        "directories": {
            "modules": "Reusable in-house modules",
            "environments/dev": "Development root module and backend config",
            "environments/staging": "Staging root module",
            "environments/prod": "Production root module (changes need approval)",
            "docs": "Architecture diagrams and runbooks",
        },
        "files": {
            "environments/dev/main.tf": "# Dev environment for {{name}}\n",
            "environments/staging/main.tf": "# Staging environment for {{name}}\n",
            "environments/prod/main.tf": "# Production environment for {{name}}\n",
        },
        "getting_started": ["cd environments/dev", "terraform init", "terraform plan"],
        "gitignore": ["", "# Terraform", ".terraform/", "*.tfstate", "*.tfstate.*", "*.tfvars", "!*.tfvars.example", "crash.log"],
    },
    "ansible": {
        "summary": "Ansible configuration management for servers (cloud or on-prem)",
        "directories": {
            "inventories/dev": "Development inventory and group_vars",
            "inventories/prod": "Production inventory and group_vars",
            "roles": "Reusable roles",
            "playbooks": "Top-level playbooks",
            "collections": "collections/requirements.yml for Galaxy dependencies",
        },
        "files": {
            "ansible.cfg": "[defaults]\ninventory = inventories/dev/hosts.yml\nroles_path = roles\nretry_files_enabled = False\n",
            "inventories/dev/hosts.yml": "all:\n  hosts: {}\n",
            "inventories/prod/hosts.yml": "all:\n  hosts: {}\n",
            "playbooks/site.yml": "---\n- name: Site\n  hosts: all\n  gather_facts: true\n  tasks: []\n",
            "collections/requirements.yml": "---\ncollections: []\n",
        },
        "getting_started": [
            "ansible-galaxy collection install -r collections/requirements.yml",
            "ansible-playbook playbooks/site.yml --check --diff",
        ],
        "gitignore": ["", "# Ansible", "*.retry", ".vault_pass*", "collections/ansible_collections/"],
    },
    "helm-chart": {
        "summary": "Helm chart for deploying an application to Kubernetes",
        "directories": {
            "charts/{{name}}/templates": "Kubernetes manifest templates",
            "docs": "Chart usage and values reference",
        },
        "files": {
            "charts/{{name}}/Chart.yaml": "apiVersion: v2\nname: {{name}}\ndescription: {{description}}\ntype: application\nversion: 0.1.0\nappVersion: \"0.1.0\"\n",
            "charts/{{name}}/values.yaml": "replicaCount: 1\n",
        },
        "getting_started": ["helm lint charts/{{name}}", "helm template charts/{{name}}"],
        "gitignore": ["", "# Helm", "charts/*/charts/", "*.tgz"],
    },
    "kubernetes-gitops": {
        "summary": "Kubernetes manifests with Kustomize overlays for GitOps (Argo CD / Flux)",
        "directories": {
            "base": "Shared manifests",
            "overlays/dev": "Dev overlay",
            "overlays/prod": "Production overlay",
            "clusters": "Per-cluster GitOps entrypoints",
        },
        "files": {
            "base/kustomization.yaml": "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources: []\n",
            "overlays/dev/kustomization.yaml": "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources:\n  - ../../base\n",
            "overlays/prod/kustomization.yaml": "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources:\n  - ../../base\n",
        },
        "getting_started": ["kubectl kustomize overlays/dev", "kubectl diff -k overlays/dev"],
        "gitignore": ["", "# Kubernetes", "kubeconfig*", "*.kubeconfig"],
    },
    "docker-image": {
        "summary": "Container image with Dockerfile and build context",
        "directories": {"src": "Files copied into the image", "scripts": "Build and entrypoint scripts"},
        "files": {
            "Dockerfile": "# {{purpose}}\nFROM alpine:3\nRUN adduser -D app\nUSER app\nWORKDIR /app\nCOPY --chown=app:app src/ ./\n",
            ".dockerignore": ".git\n.env\n*.md\n",
        },
        "getting_started": ["docker build -t {{name}}:dev .", "docker run --rm {{name}}:dev"],
        "gitignore": [],
    },
    "agent-skills": {
        "summary": "Library of agent skills (SKILL.md format) like this repository",
        "directories": {
            ".agents/skills": "One folder per skill: `.agents/skills/SKILL/SKILL.md`",
            "templates": "SKILL.md template",
            "scripts": "Validation scripts",
        },
        "files": {
            "AGENTS.md": "# Agent instructions\n\nDiscover skills under `.agents/skills/*/SKILL.md` and read the selected skill before acting.\n",
            "templates/SKILL.template.md": "---\nname: example-skill\ndescription: What this skill does and when to use it.\n---\n\n# Example skill\n",
        },
        "getting_started": ["Copy templates/SKILL.template.md to .agents/skills/<skill>/SKILL.md"],
        "gitignore": [],
    },
    "algorithms": {
        "summary": "Algorithms and data structures, one folder per topic with an implementation per language",
        "directories": {
            "algorithms": "One folder per topic: `algorithms/CATEGORY/TOPIC/LANGUAGE/` with source and tests",
            "data-structures": "One folder per data structure: `data-structures/CATEGORY/TOPIC/LANGUAGE/`",
            "docs": "Documentation (a GitHub wiki source goes in `docs/wiki`)",
        },
        "files": {
            "algorithms/README.md": (
                "# Algorithms\n\nOne folder per topic, grouped by category, for example\n"
                "`searching/binary-search/`. Inside a topic, one folder per language\n"
                "(`python/`, `go/`, ...) holding the implementation, its tests and a short\n"
                "README with the commands to run them.\n"
            ),
            "data-structures/README.md": (
                "# Data structures\n\nOne folder per data structure, grouped by category, with one\n"
                "folder per language. Document the complexity of each operation where it differs.\n"
            ),
        },
        "getting_started": [
            "git clone https://github.com/{{owner}}/{{name}}.git",
            "cd {{name}}",
            "# add algorithms/CATEGORY/TOPIC/LANGUAGE/ and run that language's tests",
        ],
        "gitignore": [
            "", "# Build output", "__pycache__/", ".pytest_cache/", ".venv/", "node_modules/",
            "target/", "build/", "out/", "bin/", "*.class", "*.o", "*.exe",
        ],
    },
    "docs-site": {
        "summary": "Documentation or knowledge base in Markdown",
        "directories": {"docs": "Documentation pages", "docs/assets": "Images and diagrams"},
        "files": {"docs/index.md": "# {{title}}\n\n{{purpose}}\n"},
        "getting_started": ["Edit pages under docs/"],
        "gitignore": ["", "# Static site output", "site/", "_site/", "public/"],
    },
}


def render(text, ctx):
    for key, value in ctx.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def load_spec(args):
    if args.spec:
        custom = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        base = ARCHETYPES.get(custom.get("archetype", "generic"))
        if base is None:
            sys.exit(f"error: unknown base archetype in spec: {custom.get('archetype')}")
        spec = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in base.items()}
        if custom.get("replace_directories"):
            spec["directories"] = {}
        spec["directories"].update(custom.get("directories", {}))
        spec["files"].update(custom.get("files", {}))
        spec["gitignore"] = spec["gitignore"] + custom.get("gitignore", [])
        if custom.get("getting_started"):
            spec["getting_started"] = custom["getting_started"]
        spec["summary"] = custom.get("summary", spec["summary"])
        return spec
    if args.archetype not in ARCHETYPES:
        sys.exit(f"error: unknown archetype '{args.archetype}'. Use --list.")
    return ARCHETYPES[args.archetype]


def tree_lines(directories, files):
    paths = set()
    for path in list(directories) + list(files):
        parts = Path(path).parts
        for i in range(1, len(parts) + 1):
            paths.add((parts[:i], i == len(parts) and path in files))
    entries = sorted({p for p, _ in paths})
    is_file = {p for p, f in paths if f}
    lines = []
    for parts in entries:
        indent = "  " * (len(parts) - 1)
        name = parts[-1] + ("" if parts in is_file else "/")
        lines.append(f"{indent}{name}")
    return lines


def build_readme(spec, ctx, directories, files):
    files = dict(files)
    files["README.md"] = ""
    if ctx["license_name"]:
        files["LICENSE"] = ""
    tree = "\n".join(["."] + ["  " + line for line in tree_lines(directories, files)])
    structure = "\n".join(f"| `{d}/` | {desc} |" for d, desc in directories.items())
    getting = "\n".join(spec["getting_started"])
    license_line = (
        f"Licensed under {ctx['license_name']}. See [LICENSE](LICENSE)."
        if ctx["license_name"]
        else "No license has been chosen yet. Until one is added, default copyright applies."
    )
    return f"""# {ctx['title']}

{ctx['description']}

## Overview

{ctx['purpose']}

<!-- TODO: who uses this, what problem it solves,
     and how it fits with related systems. -->

## Repository structure

```text
{tree}
```

| Path | Purpose |
| --- | --- |
{structure}

## Getting started

```bash
{getting}
```

## Contributing

1. Create a branch from `main`.
2. Make focused changes and keep CI green.
3. Open a pull request describing the change and how it was tested.

## License

{license_line}

---

Scaffolded on {ctx['date']} for `{ctx['owner']}/{ctx['name']}`.
"""


LICENSE_NAMES = {
    "gpl-3.0": "the GNU General Public License v3.0",
    "agpl-3.0": "the GNU Affero General Public License v3.0",
    "lgpl-3.0": "the GNU Lesser General Public License v3.0",
    "mit": "the MIT License",
    "apache-2.0": "the Apache License 2.0",
    "mpl-2.0": "the Mozilla Public License 2.0",
    "bsd-3-clause": "the BSD 3-Clause License",
    "unlicense": "The Unlicense",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list built-in archetypes and exit")
    parser.add_argument("--name", help="repository name, e.g. payments-api")
    parser.add_argument("--owner", help="GitHub user or organization")
    parser.add_argument("--purpose", help="a few sentences explaining what the repository is for")
    parser.add_argument("--description", help="one-line description (defaults to the first sentence of --purpose)")
    parser.add_argument("--archetype", default="generic", help="built-in structure (see --list)")
    parser.add_argument("--spec", help="custom JSON spec; overrides --archetype")
    parser.add_argument("--license", default="", help="SPDX key such as lgpl-3.0, used for README wording")
    parser.add_argument("--out", help="output directory (must be new or empty)")
    parser.add_argument("--no-ci", action="store_true", help="do not add a starter CI workflow")
    parser.add_argument("--dry-run", action="store_true", help="print the tree and README without writing")
    args = parser.parse_args()

    if args.list:
        width = max(len(k) for k in ARCHETYPES)
        for key, value in ARCHETYPES.items():
            print(f"{key.ljust(width)}  {value['summary']}")
        return 0

    for flag in ("name", "owner", "purpose"):
        if not getattr(args, flag):
            parser.error(f"--{flag} is required")
    if not args.out and not args.dry_run:
        parser.error("--out is required unless --dry-run")

    purpose = " ".join(args.purpose.split())
    description = args.description or purpose.split(". ")[0].rstrip(".") + "."
    ctx = {
        "name": args.name,
        "owner": args.owner,
        "title": args.name.replace("-", " ").replace("_", " ").title(),
        "module": args.name.replace("-", "_").replace(".", "_").lower(),
        "purpose": purpose,
        "description": description,
        "license_name": LICENSE_NAMES.get(args.license.lower(), args.license.upper() if args.license else ""),
        "date": date.today().isoformat(),
    }

    spec = load_spec(args)
    directories = {render(d, ctx): render(desc, ctx) for d, desc in spec["directories"].items()}
    files = {render(p, ctx): render(c, ctx) for p, c in spec["files"].items()}
    if args.no_ci:
        files.pop(".github/workflows/ci.yml", None)
    files[".gitignore"] = "\n".join(COMMON_GITIGNORE + spec["gitignore"]) + "\n"
    files["README.md"] = build_readme(spec, ctx, directories, files)

    if args.dry_run:
        print("\n".join(["."] + ["  " + line for line in tree_lines(directories, files)]))
        print("\n----- README.md -----\n")
        print(files["README.md"])
        return 0

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"error: {out} is not empty; choose a new directory")
    for directory in directories:
        path = out / directory
        path.mkdir(parents=True, exist_ok=True)
        if not any(path.iterdir()) and not any(f.startswith(directory + "/") for f in files):
            (path / ".gitkeep").write_bytes(b"")
    for rel, content in files.items():
        path = (out / rel).resolve()
        if out.resolve() not in path.parents:
            sys.exit(f"error: refusing to write outside the output directory: {rel}")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Always LF, also on Windows, so scripts and YAML work everywhere.
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    print(f"Scaffolded {len(files)} files and {len(directories)} directories in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# Repository bootstrap

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

SPDX-License-Identifier: LGPL-3.0-or-later

Detailed procedure for the repository bootstrap workflow in [SKILL.md](../SKILL.md). Scripts live in [../scripts/](../scripts/).

## 1. Gather inputs

Ask, in one message where possible:

1. **Where should the repository live?** Accept `octocat`, `github.com/my-org` or a full URL. The scripts normalize all three. Never infer the owner from the current directory or Git remote without asking.
2. **What is it for?** Two to five sentences: the problem it solves, the main language or tooling (Terraform, Python, Helm, Ansible...), the environment (cloud, local/desktop, on-prem), and who uses it.
3. **Visibility** (`private` by default), **license** (SPDX key, for example `lgpl-3.0`) and optional **topics**.

## 2. Check the owner (read-only)

```bash
scripts/check_owner.sh github.com/my-org
```

| Result | Meaning | Action |
| --- | --- | --- |
| `can_create: yes` | Personal account, org owner, or members may create | Continue |
| `can_create: no` | Another user's account, inactive membership, or creation restricted | Stop; ask for a different owner or an org owner's help |
| `can_create: unknown` | Token lacks `read:org`, or not a member | `gh auth refresh -s read:org` and retry, or confirm with the user |

## 3. Suggest names

Propose 3 to 5 options with a one-line rationale each. Good names:

- are lowercase and hyphenated, 2 to 4 words, under about 30 characters;
- describe the thing, not the team (`payments-api`, not `team-blue-stuff`);
- follow a pattern when the owner already has one; skim `gh repo list <owner> --limit 50 --json name` to spot conventions such as `terraform-aws-*` modules or `*-service`;
- avoid the owner's name, dates, and words like `new`, `final` or `test` unless intended.

Useful patterns by type:

| Type | Patterns |
| --- | --- |
| Terraform module | `terraform-<provider>-<thing>` (the Terraform Registry expects this) |
| Live infrastructure | `<org-or-product>-infra`, `<platform>-live`, `infra-<env-scope>` |
| Service | `<domain>-api`, `<domain>-service`, `<domain>-worker` |
| Helm / GitOps | `<app>-chart`, `<platform>-gitops`, `<cluster>-manifests` |
| Ansible | `ansible-<scope>`, `<fleet>-config` |
| Tooling / docs | `<topic>-toolkit`, `<topic>-docs`, `<topic>-runbooks` |

Then check availability:

```bash
scripts/check_names.sh my-org payments-api payments-service card-payments
```

"available" means no repository with that name is visible to you. A private repository you cannot see still blocks the name; creation is the final check.

## 4. Choose and preview the structure

```bash
scripts/scaffold_repo.py --list
scripts/scaffold_repo.py --name payments-api --owner my-org \
  --purpose "REST API that authorizes and settles card payments for the web shop. Python, deployed to Kubernetes." \
  --archetype python-service --license lgpl-3.0 --dry-run
```

Map the purpose to an archetype:

| Purpose mentions | Archetype |
| --- | --- |
| reusable Terraform/OpenTofu module | `terraform-module` |
| environments, accounts, dev/staging/prod infra | `terraform-live` |
| server configuration, on-prem hosts, playbooks | `ansible` |
| Kubernetes app packaging | `helm-chart` |
| Argo CD, Flux, Kustomize overlays | `kubernetes-gitops` |
| Python app, API, CLI | `python-service` |
| Node.js / TypeScript | `node-service` |
| container image only | `docker-image` |
| algorithms, data structures, multi-language exercises | `algorithms` |
| agent skills, prompts | `agent-skills` |
| documentation, runbooks | `docs-site` |
| none of the above or mixed | `generic`, or a custom spec |

For mixed purposes (for example Terraform plus Ansible plus Packer for a hybrid lab), write a custom spec based on [../assets/custom-spec.example.json](../assets/custom-spec.example.json) and pass `--spec`. Fields: `archetype` (base to extend), `directories` (path to one-line purpose), `files` (path to content), `gitignore` (extra lines), `getting_started` (commands), `summary`, and `replace_directories: true` to drop the base directories. `{{name}}`, `{{owner}}`, `{{purpose}}`, `{{description}}`, `{{title}}` and `{{module}}` are substituted.

Show the user the tree from `--dry-run` and adjust before writing.

## 5. Scaffold and write the README

```bash
scripts/scaffold_repo.py --name payments-api --owner my-org --purpose "..." \
  --archetype python-service --license lgpl-3.0 --out ./payments-api
```

The generated `README.md` contains: title, one-line description, overview (the purpose), a structure tree and table explaining each folder, getting-started commands, contributing steps, and license. Edit the overview so it reads naturally: who it is for, what it does, how it fits with related systems. Remove the `TODO` comment when done.

Python and Node archetypes include `.github/workflows/ci.yml` with `contents: read` permissions and SHA-pinned actions; `generic` runs `scripts/ci.sh` if present. Pass `--no-ci` to skip it.

## Optional: GitHub wiki

Ask whether the repository needs a wiki. If it does, set it up with the [github](../wiki-SKILL.md) skill before creating the repository:

```bash
python scripts/init_wiki.py --repo-dir ./learning-algorithms \
  --title "Learning Algorithms" --description "Algorithms in six languages." --template algorithms
```

This writes the wiki source in `docs/wiki/` (Home, sidebar, footer), a page template in `docs/templates/`, `.wiki-sync.json`, and the **Wiki sync** and **Wiki drift** workflows. Then pass `--wiki` to `create_repo.sh`.

Common mistakes this avoids:

- A top-level `wiki/` folder that is never published. GitHub wikis live in a separate repository, `<name>.wiki.git`.
- Links such as `[Page](Page.md)` that work on the Code tab but not on the wiki. The sync converts them.
- Templates or READMEs published as wiki pages.
- Wrong URLs: the wiki is `https://github.com/<owner>/<name>/wiki`; `https://github.com/<owner>/<name>.wiki` is a 404.

GitHub creates the wiki repository only after the first page is saved on the website. After creating the repository, ask the user to open the wiki, click **Create the first page**, and save. Set the repository Actions secret `WIKI_TOKEN` to a classic personal access token from an account with wiki write access. Use `public_repo` for public repositories or `repo` for private repositories. Re-run the **Wiki sync** workflow.

## 6. Preview, confirm, create

```bash
scripts/create_repo.sh --owner my-org --name payments-api --source ./payments-api \
  --visibility private --license lgpl-3.0 --topic python --topic payments
```

This prints the plan and exits. It also refuses to continue if the folder contains files that commonly hold secrets (`.env`, `*.pem`, `*.tfstate`, `*.tfvars`, kubeconfigs, SSH keys).

Ask the user to confirm the exact owner, name, visibility and license. Then add `--yes`. The script:

1. checks the name is still free;
2. fetches the license text from GitHub's license API into `LICENSE` and fills in the year and holder where the template has placeholders;
3. runs `git init -b main`, commits everything as the signed-in user (GitHub no-reply email unless `user.email` is set);
4. runs `gh repo create <owner>/<name> --<visibility> --source <dir> --remote origin --push`;
5. adds topics and prints the verified repository URL, visibility and default branch.

## Running from GitHub Actions

`.github/workflows/create-repo.yml` in this repository runs the same scripts from the Actions tab.

One-time setup by a repository admin:

1. Create a token that can create repositories under the target owner:
   - personal account: a fine-grained personal access token with **Administration: read and write** and **Contents: read and write** on "All repositories";
   - organization: a GitHub App installed on the org with the same permissions, or a fine-grained token approved by the org.
2. Add it as an Actions secret named `REPO_CREATOR_TOKEN` (Settings → Secrets and variables → Actions).
3. Create an Environment named `repo-creation` (Settings → Environments) and add required reviewers so every creation needs approval.

Then: Actions → **Create GitHub repository** → Run workflow. Leave **create** unchecked to get a preview in the run summary; check it to create. The default `GITHUB_TOKEN` cannot create repositories, which is why the separate secret is required.

## Windows (Git Bash)

- Run shell scripts with `bash scripts/<script>.sh` and the scaffolder with `python scripts/scaffold_repo.py` (or `py -3`); `python3` is often the Microsoft Store stub on Windows.
- The repository's `.gitattributes` keeps scripts at LF line endings. If you see `$'\r': command not found`, re-clone, or run `git rm --cached -r . && git reset --hard` in the clone.
- `ln -s` in Git Bash copies instead of linking unless Windows Developer Mode is on. Copy the skill folder into the agent's skills directory, or create a junction with `cmd //c mklink /J <link> <target>`.
- Pass paths relative to the current folder (for example `--out ./my-repo`) to avoid path conversion surprises between Git Bash and native Windows tools.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `HTTP 403` on create | Org restricts creation, or token lacks Administration permission | Ask an org owner; check token permissions |
| `Name already exists on this account` | A private or renamed repository holds the name | Pick another name |
| `gh: not logged in` | No credentials | `gh auth login`, or set `GH_TOKEN` from a secret store |
| Push rejected after create | Git is not using gh's credentials | `gh auth setup-git`, then `git -C <dir> push -u origin main` |
| `$'\r': command not found` | Scripts were checked out with CRLF line endings | Re-clone with the repository's `.gitattributes`, or `dos2unix scripts/*.sh` |
| `python3: command not found` or the Microsoft Store opens | Windows uses `python` / `py` | Run `python scripts/scaffold_repo.py` |
| `internal` visibility rejected | Only available in GitHub Enterprise Cloud organizations | Use `private` |

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)

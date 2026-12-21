# infra-agent-skills

[![License: GPL v3 or later](https://img.shields.io/badge/License-GPLv3%2B-blue.svg)](LICENSE)

SPDX-License-Identifier: GPL-3.0-or-later

A library of portable [Agent Skills](https://agentskills.io/) for safe DevOps and
infrastructure work. Skills are Markdown instructions, not autonomous deployment
tools: the agent still needs appropriate tools, scoped access, and human approval.

## Environments

- **Public cloud:** AWS, Azure, and Google Cloud accounts and managed services.
- **Local machine/desktop:** Linux, macOS, Windows/WSL2, and disposable dev clusters.
- **On-prem datacenters:** physical servers, hypervisors, networking, and storage.

## Skills

| Name | Category | Purpose |
| --- | --- | --- |
| [aws-infra](skills/cloud/aws-infra/SKILL.md) | cloud | Provision AWS with least-privilege IAM, safe networking, and cost controls. |
| [azure-infra](skills/cloud/azure-infra/SKILL.md) | cloud | Manage Azure resources, RBAC, networks, and budgets. |
| [gcp-infra](skills/cloud/gcp-infra/SKILL.md) | cloud | Manage Google Cloud projects, IAM, networks, and spending. |
| [terraform-opentofu](skills/iac/terraform-opentofu/SKILL.md) | iac | Plan and apply modular infrastructure with protected remote state. |
| [ansible-config](skills/iac/ansible-config/SKILL.md) | iac | Configure hosts using scoped inventories and idempotent playbooks. |
| [docker-build](skills/containers/docker-build/SKILL.md) | containers | Build minimal, multi-stage, hardened container images. |
| [kubernetes-ops](skills/containers/kubernetes-ops/SKILL.md) | containers | Deploy, debug, and operate Kubernetes and Helm safely. |
| [github-actions-pipelines](skills/cicd/github-actions-pipelines/SKILL.md) | cicd | Bootstrap new GitHub repos (names, structure, README, CI) and design least-privilege Actions pipelines. |
| [github-wiki-sync](skills/cicd/github-wiki-sync/SKILL.md) | cicd | Keep a GitHub wiki in `docs/wiki`, publish it on merges to main, and update pages for merged code changes. |
| [gitlab-ci-pipelines](skills/cicd/gitlab-ci-pipelines/SKILL.md) | cicd | Design gated GitLab CI pipelines with protected credentials. |
| [python](skills/frameworks/python/SKILL.md) | frameworks | Detect the OS and set up Python 3.11+ locally or over SSH with interactive privilege selection. |
| [jenkins](skills/cicd/jenkins/SKILL.md) | cicd | Install a local controller or connect to self-hosted and managed Jenkins to create Pipelines, trigger builds and inspect queues and agents. |
| [local-dev-env](skills/local/local-dev-env/SKILL.md) | local | Set up desktop tools, Compose, and kind/minikube environments. |
| [virtualbox-operations](skills/onprem/virtualbox-operations/SKILL.md) | onprem | Use a [resumable role menu](skills/onprem/virtualbox-operations/README.md) for [Debian guest management across hosts](skills/onprem/virtualbox-operations/references/hosts.md), headless provisioning, health checks, backup, recovery and guarded retirement. |
| [onprem-provisioning](skills/onprem/onprem-provisioning/SKILL.md) | onprem | Provision bare metal, PXE, and Proxmox/VMware workloads. |
| [linux-server-admin](skills/onprem/linux-server-admin/SKILL.md) | onprem | Maintain Linux services, networking, storage, and patches. |
| [monitoring-logging](skills/observability/monitoring-logging/SKILL.md) | observability | Operate Prometheus, Grafana, Loki, and OpenTelemetry. |
| [secrets-management](skills/security/secrets-management/SKILL.md) | security | Manage Vault, SOPS, and cloud secret stores without exposing values. |
| [infra-security-scanning](skills/security/infra-security-scanning/SKILL.md) | security | Triage infrastructure and image findings with Trivy, Checkov, and tfsec. |

## Start VirtualBox Operations

Open [the skill directory](skills/onprem/virtualbox-operations/) and run `./start.sh` on macOS, Linux or BSD, `.\start.bat` in Windows PowerShell, or `start.bat` in Command Prompt. The launcher checks Python first. Choose **1** for the physical host, **2** inside a guest or **3** on a trusted client. Use **T** for dependency setup and **G** for Git operations.

On Windows, run `.\start.bat` even when PowerShell blocks scripts. With Python 3.8+ and TLS installed, it opens the menu directly without changing execution policy. Restart an open launcher after an update.

- **New VM**. Choose **1 Physical host** then **3 Create a headless VM**. [Find an ISO](skills/onprem/virtualbox-operations/README.md#find-and-verify-a-guest-iso) online or use local media. For Debian, Enter selects the current netinst release. Ubuntu prioritizes LTS. Choose a download folder and verify the checksum. You can stop after downloading or [configure an unattended install](skills/onprem/virtualbox-operations/README.md#configure-and-install) on a compatible x86 host. Download, creation and installation each require approval.
- **Existing VM**. Inspect with **1 then 2**. For one powered-off CPU, RAM or adapter 1 cable change, choose **1 then 9** or **1 then 19** when Debian extensions are available. See the [host guide](skills/onprem/virtualbox-operations/references/hosts.md) for Windows, macOS, Debian, RHEL, Fedora, CentOS and BSD prerequisites and recovery. Native NetBSD hosting remains unverified.

Choose **H Job history** to [resume an unfinished setup, search results or clear history](skills/onprem/virtualbox-operations/README.md#job-history-and-saved-drafts). The launcher keeps private JSON records under `~/.virtualbox-operations/`. At a UUID confirmation, type the complete action, press Tab to fill in the UUID, verify the target and press Enter.

VirtualBox Operations [suggests editable target details](skills/onprem/virtualbox-operations/README.md#editable-defaults) across steps in one session. From a workstation choose **4 Remote physical host** to [run the host menu over SSH or transfer scripts and reports with SCP](skills/onprem/virtualbox-operations/README.md#remote-physical-host-over-ssh-and-scp).

For [remote Linux health checks](skills/onprem/virtualbox-operations/README.md#remote-linux-health-checks), choose **5** for a guest or **4 → select server → 6** for a physical host. Stream the sampler over SSH or copy it to the login user's home with SCP and run a verified copy. The dashboard stays on the workstation.

For a [VM performance dashboard](skills/onprem/virtualbox-operations/README.md#vm-health-dashboard) on a Debian host choose **1 → 11 → select VM → 3**. Run all checks or select network, latency, disk I/O, CPU or memory. The launcher prints trends and saves a private HTML report.

For a complete client diagnostic run choose **3 → 2**. For application checks alone choose **3 → 3**. See the [operator guide](skills/onprem/virtualbox-operations/README.md#open-the-menu) for prerequisites, checkpoints and recovery limits.

Follow the [current menu path](skills/onprem/virtualbox-operations/README.md#menu-navigation). Where offered, **B** goes back one menu, **M** returns to role selection and **R** reopens the last role or paused workflow.

Interactive terminals show **bold menu keys**, color-coded results and progress during long operations. See [terminal display and progress](skills/onprem/virtualbox-operations/README.md#terminal-display-and-progress) for plain text, ASCII and reduced motion.

Role selection, host, guest and client tools, installation and nested menus show an icon beside each choice in supported terminals. Select by number or letter. The guarded power menu uses a distinct icon for each choice, including **1 🛑 Stop**, **4 🟢 Start** and **0 🔙 Cancel**. The [complete action table](skills/onprem/virtualbox-operations/README.md#guarded-shutdown-restart-and-cpu-change) lists all eight choices.

For Debian recovery, choose **1 → 17** to diagnose ownership and [repair an unreadable root-owned settings file after shutdown](skills/onprem/virtualbox-operations/README.md#repair-a-root-owned-settings-file-after-shutdown). Use **1 → 18** for [guarded power operations and CPU changes](skills/onprem/virtualbox-operations/README.md#guarded-shutdown-restart-and-cpu-change). From a trusted workstation choose **3 → 4** to check SSH, Webmin and applications.

## Medium articles

- [Why I cut a Debian VM from eight vCPUs to two](articles/medium/why-i-cut-a-debian-vm-from-eight-vcpus-to-two.md) — a production case study with a separate walkthrough for building a fresh Debian test VM.
- [How I plan a VirtualBox CPU change from the terminal](articles/medium/changing-virtualbox-resources-from-the-terminal.md) — a Debian walkthrough with a Windows host example, offline changes, verification and rollback.

## Use with coding agents

Choose a skill's **leaf folder**, not its category folder. Native discovery paths
vary with client version; category nesting in this library is for organization,
not a promise that every client searches recursively. Copy the selected leaf
folder, including any `scripts/`, `references/`, and `assets/`, into a supported
skill location in your target project:

| Agent | Project-local installation |
| --- | --- |
| Claude Code | `.claude/skills/<name>/SKILL.md`; ask Claude to use the skill or invoke `/<name>` where supported. |
| GitHub Copilot | `.github/skills/<name>/SKILL.md` in a client supporting Agent Skills; ask Copilot to use the named skill. |
| OpenAI Codex | `.agents/skills/<name>/SKILL.md` in current clients; request the skill by name (for example `$terraform-opentofu`). |
| Cursor | `.cursor/skills/<name>/SKILL.md` in clients with Agent Skills support; ask the agent to use the named skill. |

If native discovery is unavailable, explicitly attach the chosen `SKILL.md` and
its referenced files to the conversation and ask the agent to follow it.
Do not treat `AGENTS.md` as a replacement for loading a skill. Review instructions
and scripts before allowing any execution; copying a skill does not grant consent.

Example from a local checkout (set these paths for your machine):

```sh
LIBRARY=/absolute/path/to/infra-agent-skills
PROJECT=/absolute/path/to/your-project
mkdir -p "$PROJECT/.claude/skills"
cp -R "$LIBRARY/skills/iac/terraform-opentofu" "$PROJECT/.claude/skills/"
```

Then ask: “Use terraform-opentofu to inspect this staging workspace and propose a
plan. Do not apply anything until I approve the exact plan and target.”

## Repository layout

```text
skills/<category>/<name>/SKILL.md
  scripts/       # optional reviewed helpers
  references/    # optional longer documentation
  assets/        # optional templates
templates/SKILL.template.md
scripts/validate_skills.py
.github/workflows/validate.yml
AGENTS.md
CONTRIBUTING.md
SECURITY.md
```

## Safety principles

1. Identify the environment first: cloud account/subscription/project, cluster
   context and namespace, or host/hypervisor and storage targets.
2. Prefer read-only inspection and dry runs (`terraform plan`, `kubectl diff`,
   Ansible `--check`) before proposing changes.
3. Require explicit user confirmation before any destructive or production-affecting
   action. Approval is specific to the target, scope, and reviewed change.
4. Never print, log, or commit secrets; redact diagnostics and use scoped,
   short-lived credentials. State, plans, and rendered configuration can be sensitive.
5. Always provide verification and rollback steps. Back up stateful data first;
   reverting configuration cannot recover deleted data.

## Contributing and validation

See [CONTRIBUTING.md](CONTRIBUTING.md) to add a skill or run the same checks as CI.
Participation follows our [Code of Conduct](CODE_OF_CONDUCT.md). Report
vulnerabilities using [SECURITY.md](SECURITY.md), not public issues.

## License

This project is licensed under the GNU General Public License, version 3 or
(at your option) any later version (**GPL-3.0-or-later**). See the full, unmodified
license text in [LICENSE](LICENSE).

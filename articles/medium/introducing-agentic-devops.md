# Building Agentic DevOps, One Operational Skill at a Time

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

*Why I’m building an open-source collection of 20 interactive skills for CI/CD, cloud infrastructure, containers, security and day-to-day operations.*

![Building Agentic DevOps. A source repository feeds a delivery pipeline connected to containers, cloud infrastructure, security and monitoring.](introducing-agentic-devops.png)

I started with a Jenkins job and a repository in Bitbucket. I wanted to sit at my Windows workstation, find the right job, start a build on a Debian machine and see what happened without switching between a dozen browser tabs and terminal sessions.

The first problem looked straightforward.

```text
docker: not found
```

Where should the tool offer to install Docker? On my workstation, where I’d launched the command? On the Jenkins controller? On a separate build agent? And which Linux account would actually need access to the Docker engine?

Those questions shaped [agentic-devops](https://github.com/kabiliravi/agentic-devops), the open-source repository I’m developing to bring common DevOps work into one interactive catalog. Jenkins CI/CD and Bitbucket were my starting point. The repository now covers 20 skills, from setting up a development environment to checking a Kubernetes rollout and investigating a slow virtual machine.

The question that connects them is simple. **How do I know I’m changing the right thing, and how will I know whether the change worked?**

## The first workflow crossed three systems

Installing Docker on the Debian VM got me to a better error. The CLI reported its version, the service was active, and my SSH account couldn’t access the Docker socket.

Those were three separate findings. I needed to check the account running the build before deciding whose permissions to change. Reinstalling Docker would have taken me through the same download and left me with the same question.

On a later run, Jenkins started the container. Then the build failed in a Git checkout.

I’d already managed to clone the Bitbucket repository over SSH from the Jenkins account. The pipeline, however, was using HTTPS. And the same repository had already been checked out successfully earlier in the build.

Here are the two lines I wish I’d compared sooner, with the credential names changed.

```text
Checkout SCM    using credential pipeline-reader
Prepare         Warning: CredentialId "old-reader" could not be found.
```

The Jenkins job configuration and the Git step inside the Jenkinsfile were asking for different credentials. Generating another SSH key wouldn’t explain why the HTTPS checkout requested a missing ID.

That experience gave me a reason to connect three tools in the catalog.

- The [Jenkins skill](https://github.com/kabiliravi/agentic-devops/tree/main/.agents/skills/cicd/jenkins) follows a job and its build history, inspects failures and helps compare checkout settings.
- The [Bitbucket skill](https://github.com/kabiliravi/agentic-devops/tree/main/.agents/skills/cicd/bitbucket) lets me inspect the workspace, repository, branches and access keys through the Bitbucket Cloud API.
- The [Docker setup skill](https://github.com/kabiliravi/agentic-devops/tree/main/.agents/skills/containers/docker-setup) lets me check the CLI, engine and access on the machine doing the work.

I can start from a pipeline failure and follow the evidence to the relevant tool. I can also open any one of those tools directly.

## Why I changed the way I track a build

One early version of the CLI gave me a detailed explanation of why build #4 had failed. I’d just asked it to start a build, so I assumed I was reading the result of my request.

Build #4 was from yesterday.

That’s a painful lesson to learn on a job with a deployment stage. If I don’t know whether the first request was accepted, pressing Build again could launch a second deployment.

The guided workflow now follows the queue item Jenkins returns to the build number it assigns. From the connected Jenkins menu, **R** opens that workflow. I can browse folders, page through jobs or type the full job path, review the parameters, then follow the run into a filtered log viewer.

That sequence became a pattern I wanted to use elsewhere. A service can accept a request long before the result I care about is visible.

## The work after the pipeline turns green

Imagine the build succeeds, the deployment finishes and someone says the application is still slow. Where do you go next?

Here’s how I’d use the rest of the catalog. These are separate checks I can choose based on the incident. They don’t all run automatically when a build finishes.

### First, establish where the release landed

The AWS, Azure and Google Cloud skills help check the active account, subscription or project. I want to see those details before I interpret a resource lookup. An empty result in the wrong subscription can look remarkably like missing infrastructure.

For a Kubernetes workload, I’d confirm the cluster context and namespace, check my authorization, then compare the desired and ready replicas. If the deployment asks for six replicas and only four are ready, I have a concrete reason to investigate rollout health.

![Kubernetes rollout checks from cluster context and namespace through replica readiness.](https://raw.githubusercontent.com/kabiliravi/agentic-devops/main/.agents/skills/containers/kubernetes-ops/assets/workflow.png)

### Then check what changed

The Docker build skill helps review Dockerfile and ignore rules and inspect local image settings. The Java and Python skills help check the runtime on the host where the code runs. The local development skill inventories project manifests and tools.

For infrastructure changes, I added Terraform and OpenTofu checks for formatting and state-related configuration, plus Ansible checks for inventory and rollout details. Before blaming an automation tool, I’d like to know which hosts were in scope and what the proposed change could have touched.

### Look at the service from the customer’s side

Suppose all six replicas are ready. A customer can still be getting errors.

The monitoring skill lets me enter request and failure counts for a time window and compare them with a reliability objective. At 99.9% availability, a million requests leave room for 1,000 failed requests under a simple request-based objective. If 850 have already failed, there are 150 left in that budget. That gives me a reason to ask whether another rollout should wait.

The same skill can check Prometheus rules with `promtool`. The separate security skills help review existing Trivy and Checkov reports, Vault rotation metadata and SOPS encryption markers. Each answers a specific question. A passing syntax check won’t tell me whether an alert wakes the right person.

## Some of my most useful checks happen outside the cloud

I run Debian guests on VirtualBox. When one of them was painfully slow, I tried giving it more CPU. I eventually cut it from eight virtual CPUs to two. I wrote about [that investigation](https://github.com/kabiliravi/agentic-devops/blob/main/articles/medium/why-i-cut-a-debian-vm-from-eight-vcpus-to-two.md) because the most useful experiment was one I could run without sending traffic over the network.

That work influenced how I organized the VirtualBox skill. A physical host can inspect and change VM settings. A guest can tell me what the operating system sees. A workstation can test whether a user can reach the application. I want the menu to make it obvious which perspective I’m using.

The catalog also includes Linux administration and on-premises capacity planning. And for teams using other CI systems, the GitHub skill brings together Actions reviews, repository scaffolding, wiki publishing and a separate GitLab CI menu.

## What makes this an agentic project?

When I add a skill, I’m writing for two readers. One is the person at the terminal. The other is an AI assistant that may be helping them investigate a problem.

The README explains the procedure. The `SKILL.md` file describes how a compatible agent should approach it. The scripts perform specific operations. I can review all three in a pull request.

I’ve also built shared tools for SSH target selection, keyboard navigation, saved defaults, searchable logs and editing multiline questions. Those details matter when a session drops halfway through an investigation. I want the tool to remember where I was and ask me to review the target again before an operation that changes it.

The optional assistant supports questions about a failure, retrieval from local guides and proposed improvements to a skill. For the Bitbucket incident, I’d give it the two sanitized checkout records and ask which settings could explain the difference. I can inspect the proposed request before typing **SEND**.

I’m particularly interested in what happens after the incident. If a question keeps coming up, I can turn it into a documented check, test it and make it available to the next operator.

## Try the catalog without touching infrastructure

With Git and Python 3.11 or newer, run these commands in Bash or Git Bash.

```bash
git clone https://github.com/kabiliravi/agentic-devops.git
cd agentic-devops
bash .agents/skills/start.sh
```

From PowerShell in the repository root, you can also run `.\.agents\skills\start.bat`.

1. Highlight **jenkins** and press **!**. Press **D** twice to reach **Match URL and credential ID**.
2. Press **X** to return to the catalog. Highlight **kubernetes-ops** and press **!**. Notice how the first question changes to **Confirm cluster context**.
3. Try the same walkthrough with **monitoring-logging**. This time the starting point is the number of requests and failures.

You can read all three procedures without signing in to a service. **D** records that you reviewed a step. **O** opens the actual tool. I keep those actions separate so I can teach a procedure without accidentally running it.

## Where I’m taking the project

I’m developing [Agentic DevOps](https://github.com/kabiliravi/agentic-devops) alongside the [Agentic SDLC Skill Pack](https://github.com/kabiliravi/agentic-sdlc-skill-pack). The SDLC project helps a team work from requirements through design, tests and pipeline preparation. Its deployment phase can open the DevOps catalog when both repositories are available.

The connection I want to improve next is what carries over between tools. If I’ve already identified the exact build, Git revision and agent, I’d like the next diagnostic step to offer those details for review. I still want the operator to confirm the destination, especially when moving from a build environment to a production host.

I started with Jenkins and Bitbucket because that’s where I kept losing the thread of an investigation. I’m curious where it happens for other teams. When a deployment succeeds but the service is unhealthy, what’s the first thing you have to look up by hand?

If you have a good example, [open an issue](https://github.com/kabiliravi/agentic-devops/issues) with the tools involved and the check you wish you’d had. A sanitized example is enough.

## Hashtags

#AgenticDevOps #AgenticAI #DevOps #DevSecOps #AIOps #PlatformEngineering #SiteReliabilityEngineering #SRE #ArtificialIntelligence #GenerativeAI #AIAgents #LangChain #LangGraph #Jenkins #Bitbucket #GitHubActions #GitLabCI #CICD #Docker #Kubernetes #Terraform #OpenTofu #Ansible #InfrastructureAsCode #AWS #Azure #GCP #CloudComputing #Linux #VirtualBox #CloudNative #Observability #Monitoring #Automation #InfrastructureAutomation #OpenSource #GitHub #NasimKabiliravi #Kabiliravi #AgenticSDLC #AgenticEngineering #BuildingInPublic #OpenSourceJourney #EngineeringWithAI

## References

### Project code and examples

- [Agentic DevOps skill catalog](https://github.com/kabiliravi/agentic-devops/tree/main/.agents/skills) — Browse the 20 skills and their operator guides.
- [Jenkins build monitor](https://github.com/kabiliravi/agentic-devops/blob/main/.agents/skills/cicd/jenkins/scripts/build_monitor.py) — Follow a queue item to its assigned build number.
- [Bitbucket REST explorer](https://github.com/kabiliravi/agentic-devops/blob/main/.agents/skills/cicd/bitbucket/scripts/rest_explorer.py) — See how the CLI maps menu choices to Bitbucket API requests.

### Official documentation and further reading

- [Jenkins Remote Access API](https://www.jenkins.io/doc/book/using/remote-access-api/) — Query jobs and submit builds programmatically.
- [Jenkins Git plugin](https://plugins.jenkins.io/git/) — Compare credential types for HTTPS and SSH checkouts.
- [Bitbucket Cloud repository API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — Look up repository details and required permissions.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Interpret replica counts, rollout progress and deployment conditions.
- [Implementing SLOs, The Site Reliability Workbook](https://sre.google/workbook/implementing-slos/) — Explore how service objectives and error budgets inform release decisions.

---

[LGPL v3 or later](https://github.com/kabiliravi/agentic-devops/blob/main/LICENSE) · [Incorporated GPL v3 terms](https://github.com/kabiliravi/agentic-devops/blob/main/COPYING)

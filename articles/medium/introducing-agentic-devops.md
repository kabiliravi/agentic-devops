# Jenkins could read my repository. Why did the third checkout fail?

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

*An introduction to agentic-devops, my collection of DevOps runbooks and interactive terminal tools.*

![Two checkouts succeed while a third path from the same repository ends at a locked padlock](introducing-agentic-devops.png)

Jenkins had already downloaded my pipeline. A few steps later, it told me it couldn’t access the repository it had just read.

The clue I needed was near the top of the log, hundreds of lines above the exception.

```text
using credential pipeline-reader
```

I’d been reading from the bottom up. Down there, Git had exited with status 128, Jenkins had exhausted its checkout retries, and every stage from unit tests to deployment had been skipped.

I had a good reason to suspect Docker. On an earlier run, the same job had stopped with `docker: not found`. I’d installed Docker on the Debian VM, then worked through a socket permissions issue. Now there was another warning about Git possibly running outside the container.

So I went back through the log and asked a simpler question. **What was the last thing I could prove had worked?**

Jenkins had fetched the Jenkinsfile. It had checked out the pipeline repository again in the workspace. Docker had started the build container. Then the pipeline entered a stage called `Prepare` and ran its own Git checkout.

Here’s what the last two checkouts looked like side by side, with the names changed and the log shortened.

```text
Checkout SCM
  using credential pipeline-reader
  Checking out Revision 4d46366...

Prepare
  Warning: CredentialId "old-reader" could not be found.
  fatal: Authentication failed
```

Same repository. Both URLs used HTTPS. Two different credential IDs.

I could clone the repository over SSH from the Jenkins account on the VM. That had taken some work, and I was pleased when it finally worked. It also told me almost nothing about whether the pipeline could authenticate over HTTPS.

That’s the kind of detail I want to have in front of me the next time a build fails.

## A runbook I can open from the terminal

[agentic-devops](https://github.com/kabiliravi/agentic-devops) is my collection of 20 DevOps skills. It covers work I do with Jenkins, GitHub, Bitbucket, Docker, Kubernetes, cloud infrastructure, Linux and VirtualBox.

A skill is a folder. Open the [Jenkins folder](https://github.com/kabiliravi/agentic-devops/tree/main/.agents/skills/cicd/jenkins) and you’ll find three ways into the same task.

- The **README** gives a developer a short procedure and a workflow diagram.
- **SKILL.md** gives a compatible AI assistant instructions about what to inspect, when to ask for approval and how to verify the result.
- The **scripts** let an operator work through the task in a terminal.

The piece I find most useful is a small bit of Python in the [catalog](https://github.com/kabiliravi/agentic-devops/blob/main/.agents/skills/common/catalog.py). It reads the numbered steps under “Walk through the task” in the README and displays them one at a time.

If I learn something from a failed build, I can change the checklist in a pull request. The next person opening the walkthrough gets the revised procedure. There’s no second list of steps buried in the menu code.

## Try it without connecting to a server

With Git and Python 3.11 or newer installed, open Bash or Git Bash and run the following commands.

```bash
git clone https://github.com/kabiliravi/agentic-devops.git
cd agentic-devops
bash .agents/skills/start.sh
```

On Windows, you can also start the catalog from PowerShell with `.\.agents\skills\start.bat` in the repository root.

1. Highlight **jenkins** with the arrow keys. Press **?** to read the guide and **Q** to return.
2. Press **!** to start the walkthrough. Leave the actual Jenkins tool closed for now.
3. Press **D** twice to mark the first two steps reviewed. You should reach **Match URL and credential ID**.
4. Press **P** to go back, **N** to return to the step you unlocked, or **X** to leave.

That third step is where I’d put the two checkout records next to each other. Which repository did each one request? Which protocol? Which credential did Jenkins actually use?

Marking a step reviewed only moves the walkthrough forward. It doesn’t submit a build or tell anyone that a check passed.

![Jenkins checkout diagnosis from job selection through verification on a new build](https://raw.githubusercontent.com/kabiliravi/agentic-devops/main/.agents/skills/cicd/jenkins/assets/workflow.png)

## What I’d change in the pipeline

For this failure, I’d open the Jenkinsfile at the revision recorded in the build and look at the Git step inside `Prepare`.

If it needs a fresh checkout of the same branch into the same directory, I’d first check whether it can reuse the job’s SCM configuration. If the workspace already contains the exact revision it needs, I’d ask why the extra checkout is there at all. A separate branch, subdirectory or revision could be a good reason to keep it.

If the explicit HTTPS checkout stays, I’d check whether the working credential is appropriate for that repository and visible to the job. I’d also check that the credential permits only the access the job needs.

Then I’d run a new build and look for two pieces of evidence. Did `Prepare` check out the intended revision? Did the next stage actually start?

That second question matters because I once asked the CLI to build a job and got a very convincing diagnosis of **build #4**. When I opened Jenkins, #4 was yesterday’s failure. I still had no evidence that a new build had started.

## Following one build from request to result

The [guided Jenkins workflow](https://github.com/kabiliravi/agentic-devops/blob/main/.agents/skills/cicd/jenkins/README.md) now follows the queue item returned by Jenkins to the build number it receives.

Once connected to an authorized controller, press **R** in the connected menu. You can browse folders ten entries at a time or type a full job path such as `team/qa-api`. Review the parameters and what the job can deploy before confirming.

If the request times out, the queue receipt gives you something to investigate before you press Build again. That’s especially useful when the last stage deploys an application.

When the build finishes, the viewer opens a filtered log for that run. You can search with **/** and use **J** in the investigation step to run diagnostics. For details the filter omits, open the original Jenkins console for the same build number.

## Where I use AI

I like to start with a question narrow enough that I can check the answer against the log.

> The initial HTTPS checkout succeeded. A later checkout of the same repository reported a missing credential ID. What should I compare in the Jenkinsfile and the job’s credential store before changing either?

The assistant is optional. From the catalog walkthrough, **A** opens AI help. I can choose a provider, review the request, remove anything sensitive and decide whether to type **SEND**. The [provider guide](https://github.com/kabiliravi/agentic-devops/blob/main/.agents/skills/common/README.md) explains the available choices, including a local model server.

For questions about a procedure, I can ask the assistant to retrieve passages from the local guides. I still want to see the source. If the answer says to change a credential, I want to know which checkout needs it and what evidence supports that change.

## Start with a failure you already understand

If you try the repository, pick a problem you’ve already solved. Open the nearest skill and walk through it with an old, sanitized log beside you.

Notice the first place you have to stop and supply something from memory. Maybe it’s which Linux account runs the build, how to recognize the right VM, or how to tell whether a request actually started a job.

That’s where I’d like a contribution. [Open an issue](https://github.com/kabiliravi/agentic-devops/issues) with the step you reached, what you expected to learn and the missing check. Leave out credentials, internal addresses and customer data.

For my Jenkins build, the missing check fit in one sentence. **Which credential did the successful checkout use?**

---

[LGPL v3 or later](https://github.com/kabiliravi/agentic-devops/blob/main/LICENSE) · [Incorporated GPL v3 terms](https://github.com/kabiliravi/agentic-devops/blob/main/COPYING)

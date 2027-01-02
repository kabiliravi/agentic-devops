# Diagnose a failed checkout

**Nasim Kabiliravi** · Updated 2026-12-29 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Diagnose a failed checkout workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)





For session-only HTTP login, choose **A** and confirm with **y**. Enter declines. Prefer HTTPS or a verified SSH tunnel to protect the token.

## Repair a Docker SSH bind failure

In guided build step 2 choose **E** and enter a build number or **latest**.
The CLI resolves the latest number once, checks that exact build and opens
its console without submitting a job. If it is still running, use **Y** for
history or try again later. There is no fallback to a different build.


Open **Y Build history** or **I Open console log** and select the failed build. Close the console with **Q**, then choose **M Docker SSH mount**. This menu does not start a build.

Choose **G Guided fix**. The Linux Docker daemon needs `/etc/ssh/ssh_known_hosts`
before the build container can start. That public file lets SSH recognize the
deployment server. It contains no login key. The Jenkins controller, Docker
daemon and deployment server can be three different machines.

1. **G** checks accessible sibling Git checkout roots for a unique
   `<job>.Jenkinsfile`. Check the suggested file, revision, deployment hostname,
   image and user. Use the arrow keys and Enter or press a menu letter.
   **C** continues to host selection and defers verification to the Linux wizard.
   Choose **C** if unsure. **H** explains the options and **M** ignores the file
   suggestions for this run. Esc returns without connecting. With no unique match use **A** to choose a file or enter details yourself.
   Choose **S** for SSH, **K** for a login key or **L** on the Linux daemon.
   Guided SSH repair uses a single connection to a Linux host with python3 3.10+.
   SSH displays the detected hostname automatically. A separate sudo prompt is for Linux privileges.
2. Choose the fingerprint source using the table below. Confirm the exact
   deployment name. A differing name or daemon address prompts for correction.
   `host:22` becomes `host` and other ports use `[host]:port`. Changing the
   destination discards the workstation fingerprint for that attempt.

   | Source | What to do |
   |---|---|
   | Previously verified workstation key | If the wizard finds one matching entry in `~/.ssh/known_hosts`, choose **P** on the review screen only if independently verified and approved for system-wide trust. Only the fingerprint accompanies the public hints. |
   | Deployment server is the verified daemon machine | Type **LOCAL** at the fingerprint prompt to read its root-managed Ed25519 public host key. A shared address alone does not establish identity. |
   | Separate deployment server without a verified saved key | Obtain its SHA256 fingerprint from trusted inventory or its administrator using `ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub` on the destination console. Use the public file for the actual key algorithm. |

   **P** on the review screen and **LOCAL** automatically compare the offered key when the trust
   file is missing. No private key is read. If the comparison fails, stop and
   verify the destination and key with its owner.

3. With manual fingerprint input and a missing file choose **F** to retrieve the public key matching that
   independent fingerprint or **P** for a reviewed public known_hosts file
   already on the daemon host. **H** explains both options. **B** cancels.
   A mismatched fingerprint stops the repair. Check the whole proposed file
   before typing **INSTALL hostname** with the displayed daemon hostname.
   All entries become system-wide trust. Existing files stay untouched.
4. Confirm the local image and effective user. **SMOKE** authorizes a temporary
   container without network access. A pass verifies mount readability only.
   Return to Jenkins, check the parameters and approve a single rebuild if
   authorized. Review the SSH stage and final result. For rollback ask the host
   owner to remove only the unchanged new file after checking other users.

### Optional pipeline impact check

**A** accepts an absolute checkout directory or a single Jenkinsfile. It finds
literal mount references and SSH transfer markers so you can assess how many
jobs might share the dependency. Dynamic configuration can be missed. Check
the revision. Pick a Jenkinsfile by name using arrows and Enter.
Use **N** and **P** to page through longer lists. **L** opens the report,
**A** in the viewer prepares AI help and **Q** returns to file selection.
Selecting a file opens the settings review. Esc in the picker keeps the prior
selection. No build number or file index is needed. The SSH
transport stages them temporarily on the selected host. No Jenkinsfile,
credentials or approvals are included. **V** reopens results in this menu.
Skip the check entirely when you already know the deployment settings.

### Other repair actions

- **E** exports a local plaintext incident folder after typed confirmation. Optionally enter an existing Jenkins AI Markdown report for this build. Confirm the job and build yourself. The files contain a masked console, prompt and context, analysis in Markdown and text, JSON metadata, summary, Linux preflight script and Ansible playbook. The viewer lists all eight files and their paths under `~/.config/skill-cli/incidents/`. Keep this directory private. Export before leaving the session. A partial or truncated AI response cannot be recovered from missing text.
- **D** opens [Docker setup](../../containers/docker-setup/README.md). Select the actual Linux daemon host, then **K** inside Docker setup. **P** shows the checklist. Verify the node, Docker endpoint and deployment destination separately. Never assume the Jenkins URL identifies the build host.
- After a successful smoke test, leave the repair menu and use **R Guided build**. Review the parameters and deployment authorization. Confirm container startup, SSH verification, later stages and the final result.

### Prevent recurrence

Install the reviewed [preflight script](templates/07-jenkins-docker-preflight.sh) outside the workspace under administrator control. Run it as the executor before starting a Docker container. A pipeline with a top-level Docker agent fails before its first stage, so run the check in a separate node-based job or use a node agent with a later stage-level Docker agent on the same node. Preserve the current credentials, mounts, parameters, tests and deployment approvals.

```groovy
stage('Infrastructure preflight') {
    steps {
        sh 'sh /opt/jenkins/diagnostics/jenkins-docker-preflight.sh example.invalid example/runner:approved'
    }
}
```

Replace both example arguments. This read-only check expects a local default socket. For remote daemons check the daemon host separately. If the approved file exists under a different path, review a minimal source-path change and preserve the read-only destination. Remove a mount only after proving no stage or shared library depends on it. Use [Ansible configuration](../../iac/ansible-config/README.md) for repeatable provisioning.

## SSH sign-in and Tab completion

Use **S** (or **U**) for Linux with python3 and **W** for Windows with python.
Both require Python 3.10+ and an interactive SSH terminal. **K** (Linux) and
**V** (Windows) select an explicit private key. Each uses one SSH process for
hostname verification, transfer and execution. SSH password saving is optional on previously verified direct hosts. Use **B** for bootstrap or compatibility when Python is unavailable.
That option may open multiple connections. An SSH agent can avoid repeated prompts.
The native Python installer has its own connection flow.

SSH displays the detected hostname and stages the skill automatically after login.
Verify the SSH destination and host key before connecting. For ordinary saved
defaults, Enter accepts the default. The shared editor also offers Tab for
supported confirmation phrases. Passwords and tokens have no completion.
A server sudo prompt authorizes local administration separately from SSH.

In Jenkins guided Docker repair, **S**, **K** and resumed SSH automatically
use one Linux session. If the server lacks Python, use standalone Docker setup
to prepare it first. A new repair session authenticates again.

## Terminal coding assistant

The CLI skills share an AI assistant. [Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md) shows how to review a failed build, approve a proposed change and verify the result.

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](../../common/README.md#terminal-coding-assistant).

## Review a build after switching credentials

After BIND, choose **y** to review a full Pipeline run or press Enter to defer. **V** reopens this step.
A full build may deploy. Verify test gates and approvals first. Use a checkout-only job for an isolated check.

Guided builds, **B**, **P** and guided REST build actions inspect job metadata. If every public field
has a usable default, **y** accepts all and Enter opens the editor for individual values.
Otherwise fill missing inputs and press Enter to keep displayed defaults. Use **!** to cancel a line.
Choose by number, use comma-separated numbers for multiple choices, or enter y/n for booleans.
Date and time inputs show examples or the exported format. File inputs require reviewed public files.
Use Jenkins directly for sensitive, dynamic or unsupported plugin fields. Jenkins may enforce additional
rules that its API does not expose. The final confirmation submits once and tracks the queue, result and log.

## Repair a Bitbucket HTTPS checkout and retire old jobs

Use the authenticated Jenkins API. Hosted Jenkins needs no shell access.
From **G ? C**, browse to the Pipeline or type its full path. For a failed Bitbucket HTTPS Jenkinsfile fetch, choose **G** after a standard build or in guided step 5, then **C**.
From **J** diagnostics choose **C** directly. Compare the failed build with the live job before replacing an ID.
A successful local token check does not update Jenkins. Check the configured branch for stale URLs after a workspace move.
The wizard supports a single Bitbucket Cloud HTTPS remote with an existing credential ID.
Compare the starred active ID, kind, folder or global store and description in visible default domains.
An SSH checkout key cannot authenticate an HTTPS remote.

1. **B** selects a different, unique Username with password ID. Confirm the repository owner and read permissions first.
2. Alternatively **C** creates a new ID. Use the existing token name as the Jenkins ID if unique. Never enter the secret in the ID.
   Choose **P** project, **W** workspace, **R** repository or **A** account. The first three use
   `x-token-auth` for HTTPS Git. Account API tokens use `x-bitbucket-api-token-auth`.
   This creates a Jenkins Username with password credential only. No Bitbucket token is generated.
   After verification, type **SAVE** to keep an encrypted copy on this computer or press Enter to skip.
   The vault separates token levels and IDs. Older entries may need one-time re-entry. Local encryption cannot protect HTTP traffic.
   Review the store and approve STORE. The CLI checks Git read access from this computer before storing the token.
3. Approve BIND separately. The CLI rechecks the configuration, saves the ID and reads it back.
   Verify checkout from Jenkins in a checkout-only job. Keep the previous ID for rollback. Binding alone starts no build. **V** reviews a full build using the current ID.
4. **D** inside checkout reviews one credential for removal. Check external Jenkinsfiles, shared libraries, hidden jobs and backups.
   A scan of visible XML cannot prove an ID is unused. Deleting a credential does not revoke the upstream token.

To delete the selected job directly, choose **R ? Browse jobs and folders ? select job ? D** in step 2.
Choose **A** and answer **y** to accept HTTP for this Jenkins session. Enter defaults to No.
Job cleanup, SCM repair, credential management and deployment checks reuse this decision for the same endpoint.
HTTP exposes API tokens, uploaded private keys and other secrets to interception and allows tampering. Prefer HTTPS.
The choice expires with the session. Separate approvals for writes still apply.
Review the endpoint, full name and last build. At **[y/N]**, enter **y** to delete. Enter defaults to No.
Verified removal returns to step 1 without submitting a build. Credential removal also asks **[y/N]** after its typed approval.
The main menu D still disables a job.

For job cleanup use **G ? D** or **REST API ? Guided requests ? D**. Review a top-level probe or browse for a single
Pipeline or freestyle job. Check dependencies and backups. Deletion permanently removes history and artifacts.
The CLI rechecks configuration and build state, blocks queued or running jobs, then checks the parent listing.
Deletion depends on Jenkins permissions and plugin support. If verification fails inspect Jenkins before retrying.

## Start a build from the REST API explorer

Choose **Ctrl+R ? G**. **B** reviews a regular build, **P** reviews a build with parameters and **F** handles file parameters. B and P use the same approval, queue tracking and result checks as the Jenkins menu. A build can deploy the application.

## Jenkinsfile checkout failed before Pipeline start

Choose **J** and the failed build, then **U** in Jenkinsfile access to correct a renamed Bitbucket workspace. The workspace edit uses the current authenticated Jenkins API session, including managed or container installations. No machine login is required. Prefer HTTPS because HTTP exposes the API token and job XML. Review the live job, repository owner and new URL before confirming UPDATE. The wizard edits one Pipeline SCM URL, checks for concurrent changes before saving and reads the job back. Branch, script path and credential ID stay unchanged. It submits no build. To reverse the change use **U** with the original workspace. Historical logs retain the old URL. Use **T** or **R** to test Git read access to the displayed URL separately.


Choose **J** and the failed build. When Bitbucket rejects the initial HTTPS fetch, review the job's SCM repository and credential ID. **T** tests a Bitbucket API token and **R**, **P** and **W** test repository, project and workspace access tokens respectively. Each sends one approved HTTPS Git read request from this computer. **H** explains how to select or rotate the Jenkins username/password credential. Prefer HTTPS for credential changes. PASS means Git advertised repository references or reference discovery. HTTP 200 with malformed Git data leaves token status unknown. The check cannot retrieve the existing Jenkins password, verify the agent network or prove which identity a public repository accepted. It never starts a build. Deployment SSH access is a separate check.

## Resume when the credential already exists

**J ? B** opens repair for the selected Pipeline and failed build. For manual setup, confirm the saved destination only if the account, hostname and port match. The CLI remembers the last destination for the matching Jenkins session, job and credential ID. It never restores an approval. The historical build can still report a missing credential after provisioning.

When the ID is visible, choose **N** to verify the Jenkins credential directly. No local deployment private key is required. Select a trusted Linux machine with the arrows and Enter. The picker reads Jenkins node names, labels and executor availability, and recommends a unique match from the build log when possible. Confirm the OS when unknown. **R** refreshes and **M** allows a verified manual label if inventory access is restricted. Optionally select a trusted Docker image. Verify the server host fingerprint, accept a fresh test job name in the same folder and review TRUST, CREATE and BUILD separately. A pass checks the remote username and an SCP round trip using a temporary file. The application job is untouched. Review and remove the separate test job when finished. A successful probe does not check application permissions or the deployment Pipeline's own host key configuration.

## After testing a deployment key

**T** tests passwordless SSH from the computer running the CLI. Check the displayed login and machine name. **PASS** opens a result menu. **Esc** finishes without storing a credential. **V** checks visibility of the Jenkins credential ID. **C** continues with the tested key and requires separate STORE approval. **N** tests an already stored credential from a Jenkins agent using a separate probe. A local pass does not establish agent access or change the original build result.

## Prepare a deployment service account

In Jenkins choose **J**, the failed Pipeline, then **B** for missing credential repair. At the deployment key menu choose **L**. For standalone setup choose **A** at the first Linux Server Administration menu. Enter the destination host and port, then accept `runsys-worker-sa` or specify your service account. Confirm the application slug for RunSys or enter `-` for account only.

Use an **existing administrator on the destination** with SSH and sudo. Verify the host fingerprint. Review CREATE before proceeding. The shared helper requires Linux, Python 3, useradd and Bash. It creates a home and a password-locked account without sudo grants. RunSys mode checks for conflicting system services, prepares new application and log directories, and uses loginctl to keep user services available. Existing unmanaged accounts, system units or incompatible permissions require administrator review. Rerun after resolving conflicts. Partial changes may remain.

Jenkins resumes key selection for the new account. Choose **G** to create a dedicated key or **I** to test a recognized one. Use the existing administrator when installing the public key. Review TEST and STORE separately. Verify the Pipeline SSH username and trusted host keys on the build agent before release. No application is deployed by account setup.

## SSH access without deployment

### Set up deployment access before a build

Choose **R Guided build**, select the job and press **H** at step 2. For a
failed build, **J** diagnostics and **B** credential repair use the same wizard.
Setup never submits the application job.

1. Choose **S** for a local Jenkinsfile, **W** for the Jenkins workspace or
   **M** for manual setup. Check the revision. A workspace can be stale.
2. Select a binding. The wizard recognizes literal Jenkins credential IDs in
   `file` and `sshUserPrivateKey` bindings used by SSH or SCP with `-i`.
   Enter unresolved account, host and port values from trusted inventory.
   For manual setup enter the ID, **Y** for Secret file or **K** for SSH
   username with private key, then `account@hostname:port` (default port 22).
   Use manual setup for computed IDs or unsupported command syntax.
3. Verify the destination and job folder. For an existing login use **G**
   to generate a dedicated Ed25519 pair, **I** to reuse a recognized key,
   or **F** to select an existing key file. **L** is optional Linux account
   setup with an existing administrator. For unrelated applications use
   account-only mode. Keep keys outside Git.
4. Verify the server fingerprint independently. **AUTHORIZE** installs only
   the public key. **TEST** verifies the deployment login with that key.
   **STORE** creates the matching credential after a successful test.
   Confirm the scope carefully. Top-level jobs use the controller store.
   Existing IDs are never overwritten. Use **R** in credential tools to rotate.
5. Choose **N** to verify SSH and SCP from a trusted Linux agent using a
   separate probe job. Review its host fingerprints and approvals. A failed
   probe does not roll back account creation, key authorization or credential
   storage. Review completed steps before retrying.


![Account and key workflow](assets/ssh-access.png) | [Editable diagram](assets/ssh-access.drawio)

If **J** reports a missing credential without Pipeline source, choose **B** directly if you have verified the SSH deployment binding. The wizard reuses the missing ID and asks for the destination account and host. Use **S** or **W** first when unsure. **B** handles other credential types. On remote HTTP, **B** offers HTTPS or a verified SSH tunnel for this repair and checks the job again. Choose **S** for HTTP-only Jenkins. Enter the SSH account on the machine running Jenkins and port, confirm the destination and verify the SSH fingerprint. Jenkins must listen on the Jenkins machine loopback interface at the original HTTP port. OpenSSH runs in this terminal. The CLI selects a free local port, verifies your current API login and rechecks the build. Enter at the username or N at confirmation cancels. The tunnel closes when repair ends. **H** requires a working HTTPS endpoint. A failed test gate still requires a separate application fix.

**B** starts repair for the displayed Pipeline, build and missing ID. **W** and **S** in the missing credential menu inspect source only. On the secure connection menu, **S** opens SSH to the machine running Jenkins so the CLI can manage credentials. Later, the deployment destination prompt asks about the server the Pipeline will access with SSH and SCP.

### Which key or password do I use?

| Prompt | Connection | What to supply |
| --- | --- | --- |
| Jenkins machine tunnel | This computer to Jenkins | Your SSH login on the Jenkins machine |
| Deployment key | Jenkins agent to deployment server | **I** selects a private key on the computer running the CLI. **G** creates one there. Jenkins receives this key after approval. |
| Current destination login | This computer to the deployment server | Choose **D** for normal login. Enter a password only when SSH prompts. **K** selects a local private key that already grants access to that server. |

No remote key paths are required. The new public key goes into the destination account's `authorized_keys`. If already installed, skip installation and run TEST. If you have no existing access, ask a server administrator to authorize the public key.

### Guided setup

1. Connect over HTTPS or an SSH tunnel. In **J**, choose the job and build. Select **S** for local source or **W** for workspace source, then **B** for missing deployment credentials.
2. Confirm the file binding and destination. **U** changes the wizard account, hostname or port. Keep the Jenkinsfile in sync separately. Choose **W** for guided setup. The wizard checks the local key path for this account, host, port and credential ID. If you recognize the displayed fingerprint, **I** tests that key without changing server access. **F** selects another local private key. **G** generates a pair when both files are absent. If a file is unreadable or only a public key remains, review permissions or use **R** to rotate under a new ID. No files are overwritten.
3. **TEST** checks SSH from this computer to the destination. Success skips installation. On failure check the account, connectivity and host trust before choosing **T** to retry or **A** to authorize the public key and retest. **STORE** creates the selected Jenkins credential. Use **V** to check visible IDs and **R** to rotate under a fresh ID.
4. Choose **N** for an independent probe in the same Jenkins folder. Select a trusted Linux agent label and optionally the deployment container image. Verify each host fingerprint against trusted inventory before TRUST. Approve the separate probe job and build. It checks the account, transfers a temporary marker with SCP, reads it back and attempts cleanup. Inspect the result and remove temporary files after interruption.

### Example for a separate, gated release

Require passing tests and release approval first. Provision the verified server host key in the executing account's known_hosts inside the agent or container. The probe's temporary trust file does not persist. This example stages a file in a user-owned directory. Service installation requires separate authorization.

```groovy
withCredentials([file(credentialsId: 'staging_deploy', variable: 'DEPLOY_KEY')]) {
    sh '''
        set -eu
        ssh -i "$DEPLOY_KEY" -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes deploy@server.example 'mkdir -p "$HOME/releases"'
        scp -i "$DEPLOY_KEY" -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes build/app.service deploy@server.example:releases/
    '''
}
```
For custom ports add `-p 2222` to ssh and `-P 2222` to scp.

The trusted workstation retains the unencrypted private key outside Git. Limit access to its owner. Only the public key belongs in the destination account's `~/.ssh/authorized_keys`. The server host key identifies the server separately. Any SSH account with shell access and a writable home can enroll itself if server policy allows public keys. A different operator needs sudo permission as the target account. To revoke access, remove the matching public key line and retire the Jenkins credential after checking dependent jobs.

## Manage Pipeline credentials across jobs

1. Sign in using HTTPS or a verified loopback tunnel. Open **J** on the connected menu and select a job and build. Use **S** for a checkout at that revision or **W** for the current workspace. Review the environment before acting.
2. Choose **B** inside diagnostics. The manager lists failed IDs and literal bindings, checks visible default domains in the job folder and its ancestors, and distinguishes Secret file, Secret text, Username with password and SSH username with private key. Unknown, conflicting and dynamic bindings need source review. **E** is the specialized path for Secret files used as deployment SSH keys. **G** handles Git checkout credentials.
3. Choose the exact ID. Confirm the proposed type and source. A visible ID is never overwritten. Check restricted domains and job access before treating an unseen ID as missing. Use hidden input or an approved file outside Git. Never paste credentials into AI chat.
4. Review the controller and scope. A top-level job uses controller-wide credentials. A folder credential is shared with descendants. Approve STORE only after confirming the scope. The manager submits once, verifies ID, kind and description, then returns without launching a job. Inspect the store after any uncertain result.

Credential repair ends a pending build confirmation. It does not disable schedules or webhooks. If tests failed but deployment started, pause external triggers before provisioning and fix the test gate first. Verify a controlled failure prevents deployment, then separately authorize any future release.

## Deployment SSH wizard

When a guided build reports a missing credential, closing the log opens diagnostics. Choose W for workspace or S for local source. A matching Secret file and SSH target brings up B to start guided repair immediately. Esc skips the offer. Port 22 is assumed.

Connect through HTTPS or a verified SSH loopback tunnel and sign in. Open **J** in the connected menu, choose the job and failed build, then **S** for the local checkout and relative Jenkinsfile or **W** for workspace source. Under Prerequisites choose **E → W**. Review the literal SSH credential ID, Linux SSH account, host and port against your inventory. Dynamic bindings require manual review.

Choose **I** for an existing dedicated unencrypted key or **G** for a new Ed25519 pair under the current user's ~/.ssh. Keep that directory private and outside source control. Only authorize a new public key if needed. An existing login to the deployment account or an operator with sudo on the destination is required. Verify the server fingerprint independently. AUTHORIZE appends persistent shell access. TEST checks the exact key from this machine with strict host verification. STORE uploads the private key using the selected binding type to the job folder or controller-wide for top-level jobs. Check the trust of every job in scope first.

**V** checks visible IDs. **A**, **T** and **C** perform individual steps. **P** reviews risks. **R** stages a new ID. Finish W, update the reported Jenkinsfile binding in source control and verify the agent before retiring the old ID and public key. No automatic revocation or deployment. If interrupted, check V and use I to resume. A failed upload can leave the public key authorized. Remove only the matching entry if abandoning setup. Metadata verification does not test a Jenkins build.

## Tests failed but deployment started

Open **J** for the affected build. Review the local diagnosis before retrying. A SQL mock mismatch, URL panic or incomplete Go mock can fail tests even if the script returns success. Run the module tests and ensure the script and Pipeline propagate failures. Check shell pipelines, ignored exit statuses and unconditional deployment stages.

When Jenkins reports a missing binding, use **W** for workspace source or **S** for a checkout at the build revision. Choose **B** under Prerequisites to compare literal binding hints with accessible credential IDs. A matching ID alone cannot prove job access. Verify the kind in withCredentials and provision the approved deployment secret in the appropriate scope. Inventory reads metadata only. Provisioning requires separate approval.

### Keep the AI response with the incident

Interactive replies are saved while they arrive under `~/.config/skill-cli/reports/`. The path is above the viewer. Press **F9** to copy it for the incident export or **F8** to copy all loaded text. **Up** pauses following, **Down** returns to the bottom. **Esc** asks before cancellation. **S** after generation saves another Markdown copy. Check that the response finished before relying on its recommendations.

### Find a build and ask about its console

From the connected Jenkins menu, choose **Y Build history** and browse to a job. Select a build by its displayed letter. **N** lists older builds and **P** lists newer builds. **R** refreshes history. Use **I Open console log** when you know the job path and number. Running builds show a snapshot. Reopen to refresh. Neither action submits a build.

In the full console, search with **/** and press **A** on a relevant line or use **F10 > AI > Ask about this log**. The editor includes a temporary absolute path, up to 4,800 characters for short logs or a nearby excerpt for long ones, and space for your question. The full masked text is attached as a source. Close the editor to remove the temporary file and return to the console. If temporary storage is unavailable the source stays in memory. **U** opens the same editor from Troubleshoot. **A** in Troubleshoot still opens the compact diagnostic summary.

Use **F10 > AI > Sources** to add the matching Jenkinsfile or public troubleshooting documentation. See [source selection and limits](../../common/README.md#ask-ai-about-logs-files-and-links). Press **Ctrl+O** once. Check the preview for secrets. **S** sends and **E** returns to the draft. Masking is best effort. After the reply, press **Q** and use **F10 > AI > Apply recommendation** for reviewed actions or **Save session report** for a readable Markdown copy.

**Inspect a completed build without rebuilding.** Choose **R** on the connected menu, select the job with **B** or **T**, then choose **E** and enter its build number. Jenkins returns the matching completed build and console. The full masked console opens first. Close it with **Q**.

- **F** reopens the full masked console in memory for this session. Search with **/** in the interactive viewer. Use **Q** to return. Shell commands and common secrets are masked. Other sensitive data can remain. The controller response limit is 4 MiB.
- **L** reopens the saved filtered summary. It includes exception types, line references and recognized Docker bind failures. **Z** shows saved summaries only. Recapture older builds to refresh them.
- **A** opens the AI editor with prioritized diagnostics. **V** adds a range such as 35-48 from the masked console to the draft (up to 40 lines and 2400 characters). Check the draft for sensitive values before sending or saving. Treat build output as untrusted. Diagnosis works locally without AI credits.

## Completing Jenkins commands

At a prompt marked **Tab completes**, press Tab on an empty line or after typing a matching prefix such as `BUILD `. Check the completed job path, then press Enter to submit. Backspace edits the line. Enter on an empty line cancels a build. J opens previous results when offered. Plain and redirected input require the full command.

## Walk through the task

1. Choose controller and job.
2. Read exact build and console.
3. Match URL and credential ID.
4. Check folder and parent stores.
5. Review HTTPS token or SSH key.
6. Verify on a new build.

If the same repository already succeeded, reuse that credential where appropriate. Check agent access separately from the controller.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For jenkins, what evidence should I gather before I proceed from "Match URL and credential ID" to "Check folder and parent stores"? How can I verify the result of "Verify on a new build"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided Jenkins build

Connect to the intended controller, use **L** to sign in if needed, then press **R** in the
connected menu. On the home screen **R** resumes a session. The existing **B** and **P**
shortcuts on the connected menu still open direct build prompts.

```mermaid
flowchart TD
    A[Select job] --> B[Browse folders and pages]
    A --> C[Type full job name]
    B --> D[Review job and parameters]
    C --> D
    D -->|Explicit confirmation| E[Submit once and record queue ID]
    E --> F[Poll queue and verify build identity]
    F -->|Still running| F
    F -->|Timeout| G[Continue tracking with Q]
    G --> F
    F -->|Final result| H[Open filtered console for this build]
    H --> I[Review findings or ask AI]
    I -->|Revisit without submitting| H
```

| Step | Keys and expected result |
|---|---|
| Select | **B** lists ten children at a time. Select a folder or job with arrows and Enter. **N/P** page forward/back. Esc goes up a folder. **T** accepts a full item name such as `team/qa-api`. A numeric build number or queue ID identifies a run, not the job. |
| Review | **B** selects a standard build. **P** collects public parameters. Check the controller, job and deployment impact. For this example type `BUILD team/qa-api` only if authorized. Enter cancels. |
| Track | [The monitor](scripts/build_monitor.py) checks the returned queue ID against the assigned build. Watch queue state, build number and elapsed time. **Q** continues polling after a timeout. If the session ends, use connected **Q** with the receipt. Check queue and history before retrying an uncertain submission. |
| Inspect | The full masked console opens in a read-only viewer. Use arrows, Page Up/Down and **/** to search. **Q** closes the viewer. **F** reopens the console. **L** opens the filtered summary. If capture fails, check Job/Read permission and use **L** again. |
| Investigate | **J** runs diagnostics for this build. **A** opens the assistant. Choose **H** to use the filtered evidence or **C** to include a selected skill file and propose a patch. Review the preview before **SEND**. **DRAFT** saves advice outside Git. Test any edits independently. |

Within the [guided flow](scripts/guided_build.py), **K** revisits the previous step and **N**
moves through unlocked steps. Backtracking after a receipt cannot issue another build.
Exit the flow to start a different run. Stopping the viewer or polling leaves Jenkins running.
For a deployment, follow the service owner's rollback plan. A build cannot undo an earlier deployment.

## Guided operations and AI

Highlight **jenkins** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Match URL and credential ID.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Verify on a new build.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

In the REST request body menu choose **B** for JSON or **W** for XML. Use only public inputs. Ctrl+O accepts the buffer. The existing request approval still applies.

## Menu help

Highlight a row and press **?** to read its guide. Scroll with arrows or Page Up/Down,
search with **/** and return with **Q** or Esc. For [provider keys and menu controls](../../common/README.md),
open **@**, highlight a provider and press **?** before signing in.

---

[GPL v3 only](../../../../LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.

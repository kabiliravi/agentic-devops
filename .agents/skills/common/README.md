# AI provider setup and menu help

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

Use **@** to open AI help. Highlight a provider and press **?** before choosing it.
In a line-based terminal enter **?O** for OpenAI or **?** for all providers.
At the hidden API token prompt type **?** and Enter for the selected guide.
Press **Q** or Esc to return. No account or package installation is required to read help.

## Guided review and run history

In skills using the shared Python action menu, use these controls after selecting the target.

At the action menu press **7** to review an action. Choose **H** for help,
**B** to back out or **C** to continue with the usual checks and approvals.
**8** lists recorded actions and **9** opens the latest. **Z** opens session logs.
A selection records intent. Verify the outcome before repeating a change.

Receipts live in the skill's temporary log directory under `runs` on the
executing host. They can expire. They contain the action key, fixed events
and, where available, declared prerequisites and their status. They omit raw
command output and user input. Use the service's own history for authoritative
results. In plain mode enter a run number or press Enter to leave the list.

Jenkins keeps guided builds and build history. VirtualBox uses 7 for local role review and H for job history. Native Python bootstrap scripts run independently.

In a full terminal, press **A** in the viewer to prepare an AI draft with the
path and evidence. Use **/sources** to add text files or public HTTPS sources.
Review the request with **Ctrl+O**, then **E** to edit or **S** to send.
Mouse selection belongs to the terminal by default. Drag and use the terminal copy shortcut. For in-app mouse tracking set SKILL_MOUSE_CAPTURE=1 before launch. Ctrl+V pastes clipboard text into Windows editors. Use Shift+arrows for keyboard selection. **F6** starts or clears a keyboard mark. Move with the arrows and press **Ctrl+C** or **F7** to copy the selection to the system clipboard. **F8** copies loaded text and **F9** copies the path when available.
Scroll up during streaming, use **End** to follow again and **Esc** to review
cancellation. Check the displayed Markdown path under `~/.config/skill-cli/reports`
on the executing host. **Save As** creates another copy.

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

Run from the project directory you want to work in. With Python 3.12, add this trusted checkout's root to your user PATH or invoke the launcher by absolute path. On Unix, run `chmod +x assistant` in the checkout first. Choose one checkout if both are installed. The same command works in an IDE terminal or over SSH on a configured host.

```text
assistant --provider copilot
assistant --provider ollama --model your-installed-model
assistant resume --provider openai
assistant --provider openai -p "Suggest tests for the following function: ..."
```

### Guided session controls

Use **F10 > AI > Review latest report** or submit /latest to read the most
recent exported Markdown report for this skill. A opens an AI draft for
review. Check excerpts and attachments for sensitive information before
sending. Command previews identify the local OS and working directory.
Review the purpose, argument list and expected result before approval.

In an interactive terminal, use Ctrl+O to accept a workspace or follow-up
draft. Read the outgoing request with normal line breaks. Press E to edit,
Ctrl+O to return to review, S to send, or Esc to cancel. Read action
previews separately and type YES only to approve the displayed action.
Q closes a result and returns to the workflow. Use /history for earlier
steps or /exit to return to the conversation.

Guided mode reuses the current provider login for the matching resource
until expiry. When prompted, enter the named provider's key only in the
hidden credential field. Leave it blank to cancel. Keep keys out of drafts,
model questions, logs and command arguments.

In the AI editor choose **F10 > AI > Repair with agent** or submit `/agent`. Select a local project directory, including either skill repository itself. The agent receives sanitized excerpts of the log, chat and draft as reference, uses the selected provider profile when available, and waits for your instructions. Review the context before sending. Type YES only for actions you understand. Use `/save` to checkpoint manually and `/exit` to return the session report to the conversation. Restart the CLI after editing its own source.

For example, ask the agent to inspect the Jenkinsfile, identify the Docker daemon target, propose a minimal change and run the relevant tests. Commands start on the local machine. A remote fix requires a configured connection, permission and approval. A repository edit alone cannot provision a remote host. A copied skill also supports `python scripts/skill_ai.py --agent --help`.

### Review, act and keep a session report

Press **F10** and then **A** in the editor or log viewer. Use the arrow keys and Enter to select an item. If your terminal intercepts F10, press **Ctrl+]**. Esc closes the dropdown.

1. Press **Ctrl+O** once in an AI draft. Read the assembled request, including context excerpts. **E** or **Esc** returns to the draft at the same cursor position. **S** submits it. The preview also has an F10 Decision menu.
2. Watch the live response in the log viewer. Streaming providers append text during generation. Buffered providers display progress until the answer arrives. The interactive worker allows 300 seconds by default. Set `SKILL_AI_TIMEOUT` to 30-1800 seconds to change this limit. A provider may time out earlier.
3. Read the response in the searchable viewer. For troubleshooting, press **Q** when finished reading. Select **M** for a read-only copy of the numbered steps, **G** to name the option or steps for a guided session, or **B** for conversation. Manual mode runs nothing. In guided mode verify the local workspace and review each proposed action before approval. Choose **AI > Apply recommendation** or submit `/apply` to open the repair agent with the recommendation and a request for verification and manual steps. Check the workspace and approve individual actions. Use `/exit` to bring results back to chat.
4. Choose **AI > Save session report** or submit `/report`. Review the readable Markdown export, press **Q**, then **S** to write it. The viewer shows the full path and content. Reports live under `~/.config/skill-cli/reports/` and include the available prompts, replies, selected reference excerpts, returned agent results and current unsent draft. No full source archive or hidden model reasoning is included. Reopened snapshots contain only their retained history.
5. Keep reports private. They are plaintext and redaction is best effort. Use **Save conversation** for an encrypted, resumable snapshot instead.

### Live viewer, autosave and clipboard

Sending a request from the interactive AI editor creates a readable Markdown file in `~/.config/skill-cli/reports/` with the reviewed prompt, selected context, response and completion status. Text is saved as it arrives. The last unfinished word may be held briefly for redaction. Keep this folder private. Cancelled or timed-out runs keep partial text. The separate **Save session report** command combines the retained conversation across requests.

The path appears above the box. Use **Left/Right** to scroll it. If autosave fails, use Save As when generation stops.

| Key | Action |
| --- | --- |
| Up, Page Up, Home | Read earlier output without losing your place as more arrives |
| Down or End | Jump back to the bottom and follow new output |
| Esc during generation | Pause local display and ask whether to cancel. Enter or N resumes. Y terminates the local worker. The remote provider can continue processing or billing. |
| F6, arrows, F7 | Mark a range and copy the selection to the system clipboard |
| F8 | Copy all loaded text in an editor or viewer, including off-screen lines |
| F9 | Copy the full file path in a file-backed viewer |
| S after generation | Save As a new absolute Markdown path. The original is kept and existing files are never overwritten. Also available through F10 > File. |
| Q after generation | Return to the editor |

Clipboard actions use the computer running the CLI. Linux needs a graphical clipboard and wl-copy, xclip or xsel. A remote SSH host may have no clipboard. Clipboard history can retain sensitive information.

### Ask AI about logs, files and links

In the interactive log viewer press **A** or **F10 > AI > Ask about this log**. Type your question below the log preview. Exit the editor to resume at the same line. The saved-log viewer attaches the displayed preview only. Use the Jenkins full console for complete build output.

Use **F10 > AI > Sources** or `/sources` in the AI editor to attach up to four UTF-8 text files or direct public HTTPS text URLs, each up to 4 MiB. Enter a local path or URL and submit with **Ctrl+O**. The client reads the source when you add it. A URL contacts the public host immediately. Redirects, private addresses, credentials in URLs, queries, compressed data and binary documents are unsupported. For private Jenkins logs use the authenticated console viewer.

Open Sources again to see names and part counts. Close the list with **Q**, then enter a new source or one of these commands.

| Input | Result |
| --- | --- |
| `part 1 3` | Include only part 3 of source 1 |
| `auto 1` | Restore automatic selection for source 1 |
| `remove 1` | Detach the first source |
| `clear` | Detach all sources |

The editor holds 24,000 characters. Sources are separate snapshots. The client divides text into 3,000-character parts and selects up to four parts total per request using question terms and error indicators. Review the numbered excerpts in the outbound preview. A model receives selected text and the draft, including any visible paths. It cannot read a local path on its own. No automatic sequence of paid requests runs. Model limits vary. Select individual parts or shorten the conversation if a provider rejects a request.

Review the preview. Press **E** to redact the draft or remove sources before sending. Removing a source leaves any text already copied into a draft or prior chat intact. Sources are not restored from saved chats. Reattach them to use them again.

### Choose a provider

Use `--help` for routes. Use `/provider claude`, `/provider gemini` or another name to switch. This clears the model override. Use `/model ID` to set one or `/model` to reset. Set defaults with ASSISTANT_PROVIDER and ASSISTANT_MODEL. Verify model access with your provider. Usage can incur charges.

| Route | Setup |
| --- | --- |
| ollama, local | Default route uses the local OpenAI-compatible endpoint on port 11434. No Python SDK is required for loopback. Start the server separately and specify a model. ASSISTANT_RESOURCE overrides the port. |
| openai, claude, gemini, groq | Enter the API key at the hidden prompt or inject ASSISTANT_O_KEY, ASSISTANT_C_KEY, ASSISTANT_G_KEY or ASSISTANT_Q_KEY respectively. |
| azure, foundry | Set ASSISTANT_RESOURCE to the resource name and supply the deployment as the model. Use ASSISTANT_Z_KEY or ASSISTANT_F_KEY. |
| copilot | Use the existing GitHub Copilot CLI login through the Copilot SDK. |
| codex, claude-cli | Install and authenticate the vendor CLI separately. Interactive mode invokes it in a temporary directory with read-only sandboxing or built-in tools disabled respectively. Native clients can use local configuration, credentials and integrations. Only use trusted installations and profiles. |

SDK routes use the package versions in the provider guide. Interactive setup offers installation into a provider environment. For CI install langchain-core and the provider package into the running Python environment. Inject keys from a secret store. Headless mode accepts supplied text only, disables the assistant tool loop and checkpoints, and returns nonzero on failure. It excludes native CLI routes. Never pass secrets in prompts.

### Review and resume

Describe an objective, such as ?Find the failing parser test, explain the cause and propose a minimal patch.? Each step previews the context sent to the selected provider. Type YES to approve. SDKs with streaming support show complete lines as they arrive, followed by the assembled response. Other routes return a complete reply. The agent accepts one JSON tool proposal per step for up to 12 steps per turn.

File listing, literal search, UTF-8 reads, skill loading, Git inspection, commands and tests require review. Edits require a unique match and show a unified diff. Creation requires an unused path and an existing parent. Review changes with Git and keep a backup before editing. To undo an edit, restore just the reviewed hunk from your backup or use interactive Git restore. External actions may be irreversible.

To use an optional trusted stdio MCP server, install the Python mcp package and append `--mcp python /absolute/path/server.py` last. The model can request discovery or a named call. Each call starts a new server. Commands, tests and MCP servers run with your OS permissions and can access files, credentials and networks outside the project. Review every argument and any scripts involved. Treat model output as untrusted. Redaction is best effort.

Use `/history` to inspect events. The model sees the latest 24,000 characters of serialized history, including tool results. Switching providers can share prior context with a different service after approval. The latest interactive session per resolved working directory is encrypted under the user conversation folder using Windows DPAPI or Linux systemd-creds. Starting another chat in that directory replaces the checkpoint on first save. Avoid concurrent writers. Use `--no-save` to disable autosave or `/save` to checkpoint manually. When encryption is unavailable, autosave warns and keeps events in memory. Resume restores events only. Select your provider and model again. It does not replay commands or undo file changes.

## Save and resume assistant conversations

In the **@** editor press **F10**, release it, then press **A**. Choose **Save conversation** or **Load conversation**. Plain terminals accept /save and /load. Each save creates a new encrypted snapshot with the current mode, all three drafts, recent conversation and last reply. Use arrows, Page Up/Down and Enter to preview a saved chat. Q returns from preview. Choose L to replace your current drafts. Save them first if needed. Loading keeps the current skill and provider, sends nothing and never runs tools.

Both repositories share ~/.config/skill-cli/conversations under the same OS user. Names contain a UTC time and random suffix. Recent conversation is limited to 120,000 characters and follow-up previews use a shorter excerpt. Review sensitive text before saving. Redaction is best effort. Encryption uses Windows user DPAPI or Linux systemd-creds --user. If unavailable, saving stops. Tokens remain in the separate OS-bound vault, outside the picker and preferences.

## Remembered assistant and conversation

The first interactive selection saves provider, model ID, endpoint resource or local port and login mode alongside shortcut overrides in ~/.config/skill-cli/shortcuts.json. Tokens belong in the OS vault. Choose SAVE once for reuse across launches. A session-only token stays in memory. Authentication rejection prompts for login again. Network errors and quota limits preserve the selection. Restricted skills only reuse allowed providers.

The editor title shows the active provider and model. Use F10 then A for Conversation, Change provider or model, Manage login or New conversation. Press Ctrl+O once to review, then S to send or E to return to your draft. Follow-ups reuse the current model and show recent reply text above your draft. Review the included excerpts before changing providers. Conversation text stays out of preferences. Plain mode supports /chat, /select, /login and /clear.

## Test OpenAI or Copilot access

In **@**, accept your draft with Ctrl+O. For OpenAI use an API key with an active API budget. For Copilot choose C to use the current Copilot CLI profile and its settings after signing in with /login in that CLI, or Enter for a saved or new token. Token mode keeps the profile isolated.

At the model picker choose **T**, select the model and type **TEST**. This sends only “Reply with OK.” and can incur charges. A successful response selects the model. Review the real request separately before SEND. If the request fails, R reopens provider selection with the same draft. A network block before authentication leaves token validity unknown.

## Troubleshoot from the editor

Press **@** to open the troubleshooting draft. It starts with supplied evidence or the latest available skill log excerpt, skipping empty starts. Jenkins prefers the latest filtered build summary. Check the job and build number, and remove sensitive details. Filters can miss secrets.

Use **F10 → A** or **Ctrl+] → A** to switch between troubleshooting, guide retrieval and script customization. Each keeps a separate draft during this session. **Run local test** lists the selected skill's Python unit tests. Review the file and command before RUN. Test code runs with your permissions and can affect files and services. Its output returns to the draft. No model-generated shell command runs automatically.

**Ctrl+O** reviews the request and provider choice. Press **S** in the interactive review or type **SEND** in line mode. After a provider failure, press Enter to reopen your draft and try another model or provider. F4 rewrites text within the editor. In plain mode use /h, /r, /c or /test and a single dot to review.

A model list only verifies catalog access. For a billing error, check your API project credits. For temporary throttling, wait before retrying. For Copilot use a fine-grained token with Copilot Requests access and a Copilot-enabled account. Choose N to replace rejected saved credentials.

## Terminal menus and shortcuts

In the full-screen editor, log viewer, file picker and read-only guide, press F10 or Ctrl+] and then the bracketed menu letter. Alt or Option is optional. Use left/right to change menus, up/down to choose an action, Enter to run and Esc to close. Option must send an Escape prefix. F4 opens editor AI assistance.

Under Help choose Change shortcuts, select an action and choose an available function key or Alt letter from the list with Enter. Reset this view restores defaults. Both repositories share per-view overrides in ~/.config/skill-cli/shortcuts.json under your OS account. Only shortcut and nonsecret assistant preferences belong there. Read-only views keep editing disabled.

## AI in the multiline editor

Press **F4** to generate or refine a selection, or the entire buffer when nothing is selected. Plain terminals use **/ai**. Choose an enabled provider (OpenAI, Claude, Gemini, Antigravity, GitHub Copilot or Groq where permitted). Review the exact outbound content before SEND. Never share secrets or private feedback without consent. Close the suggestion with Q. R replaces, A appends, Enter discards. Ctrl+Z undoes and Ctrl+O accepts. Use UI.edit for multiline public text and hidden UI.ask for credentials.

## Provider access and model discovery

Enter or reuse the credential first. Copilot checks sign-in before listing models. For providers with a combined check, the first read-only catalog request checks access before the CLI processes IDs. A rejected request stops selection. Check permissions for 403 and retry later for rate limits. Catalog access alone cannot guarantee inference access. A local server may allow anonymous discovery. Where discovery is unsupported, use M for a known deployment ID. This leaves access unverified until a successful reply.

Browse IDs with B, refresh with R or choose a number or exact ID. Enter accepts the suggestion when available. It favors compact chat models and considers Copilot multipliers when supplied. This is a cost heuristic, not a live price quote. Antigravity uses Gemini's catalog and runtime compatibility may vary. Review the prompt before SEND.

## Credential safety and troubleshooting

Use a trusted machine. The selected machine runs the provider client and owns any saved login.
Choose the correct project, restrict permissions and set a budget or expiry where available.
Enter the secret only at the hidden token prompt. Never include it in a question, log, README or Git commit.
An existing vault offers U to reuse, N to replace after verification, O to enter once and F to forget locally.
SAVE is optional after a successful request. Forgetting a local copy does not revoke the remote key.
Revoke exposed keys at the provider, replace the stored login and check usage.
Verify a new key with a short non-sensitive H request and inspect the preview before typing SEND.
Requests can incur charges. For 401 check key and expiry, for 403 check model and project permissions,
for 404 check the deployment name or endpoint, and for 429 check billing and rate limits.

## Provider setup

### [Z] Azure OpenAI

1. Open the [Azure portal](https://portal.azure.com/) and select the subscription and Azure OpenAI resource.
2. Under Resource Management open Keys and Endpoint. Copy one active key and note the resource name.
3. In [Foundry](https://ai.azure.com/) deploy a supported chat model or copy an existing deployment name.
4. Enter just the resource name, verify https://RESOURCE.openai.azure.com/openai/v1/ and enter the deployment name as Model ID.
5. Paste the resource key at the hidden prompt. If local key authentication is disabled, this key-based option cannot sign in. Ask the resource owner about approved access.

[Microsoft endpoint guide](https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/sdk-overview)

### [F] Microsoft Foundry

1. Open [Microsoft Foundry](https://ai.azure.com/) and select the project containing the model deployment.
2. Find its connected Foundry resource. Open that resource in the [Azure portal](https://portal.azure.com/) and copy a key from Keys and Endpoint if key access is enabled.
3. Copy the deployment name from the model deployment. Enter the resource name without the project path.
4. Verify https://RESOURCE.services.ai.azure.com/openai/v1/ and use the deployment name as Model ID. This adapter requires a deployment supporting the OpenAI-compatible API.
5. Enter the matching resource key. A project URL or an Entra access token is not a resource key.

[Microsoft SDK and endpoint guide](https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/sdk-overview)

### [V] Vertex AI express

1. Follow the [Google Cloud express mode setup](https://docs.cloud.google.com/gemini/platform/models/start/express-mode) and sign in with an eligible Google Cloud account.
2. Complete express onboarding and copy the API key provided by the express console. For an existing express account, open its API keys page and create or select a key.
3. Choose a model available in express mode. Paste the express key at the hidden prompt.
4. This adapter uses the Google Gen AI client with Vertex enabled. It does not load a service account JSON file. Check express eligibility, billing and quotas if onboarding is unavailable.

[Google Cloud console](https://console.cloud.google.com/)

### [L] Local OpenAI-compatible

1. Start a trusted local server with a chat model installed. For Ollama, check installed names with `ollama list`.
2. Enter the loopback port. Ollama normally uses 11434. Confirm http://127.0.0.1:PORT/v1/ is your server.
3. Select a listed chat model. B browses, R refreshes, M accepts an exact ID and X returns.
4. Leave authentication off for an unauthenticated server. If your server enforces authentication, create a token in that server's own configuration and answer Y. Never send a cloud key to this endpoint.

[Ollama compatibility guide](https://docs.ollama.com/openai)

### [T] CrewAI analyst and reviewer

1. This skill configures both CrewAI agents to use OpenAI. Open [OpenAI API keys](https://platform.openai.com/api-keys).
2. Select a funded project, create a secret key, give it a purpose-specific name and copy it immediately.
3. Choose an accessible OpenAI chat model and enter the OpenAI key. No CrewAI platform token is required here.
4. SEND authorizes both analysis and review. Budget for multiple model calls.

[CrewAI model configuration](https://docs.crewai.com/en/concepts/llms)

### [M] Microsoft AutoGen review

1. The two AutoGen agents in this skill use the OpenAI chat client. Open [OpenAI API keys](https://platform.openai.com/api-keys).
2. Select an API project with billing and model access. Create and copy a new secret key.
3. Select an OpenAI model supported by the client, then paste the OpenAI key. An Azure resource key belongs under Z or F.
4. SEND starts the analyst and reviewer exchange and may incur multiple charges.

[AutoGen OpenAI client](https://microsoft.github.io/autogen/stable/reference/python/autogen_ext.models.openai.html)

### [O] OpenAI

1. Sign in to the [OpenAI API key page](https://platform.openai.com/api-keys) and select the intended organization and project.
2. Choose Create new secret key, name it for this CLI and grant only the permissions needed for the model requests.
3. Copy the key immediately. Choose a model available to your API project and paste the key at the hidden prompt.
4. Check API billing and model access separately from your ChatGPT subscription.

[OpenAI key management](https://help.openai.com/en/articles/4936850-where-do-i-find-my-openai-api-key)

### [C] Claude

1. Open the [Claude Console API keys page](https://platform.claude.com/settings/keys) and choose the intended workspace.
2. Create a developer API key, name it for this CLI and copy the secret.
3. Enter an enabled Claude model ID, then paste the developer key. Check workspace access and API credits if a request fails. Your Claude chat login cannot be used as a key.

[Claude API key guide](https://platform.claude.com/docs/en/get-api-key)

### [G] Gemini

1. Sign in to [Google AI Studio](https://aistudio.google.com/apikey) and accept the relevant terms.
2. Choose Create API key and select or import the Google Cloud project that should own usage. Copy the new key.
3. Choose an available Gemini Developer API model. Paste the key and check project restrictions and quotas if access fails.
4. Use V for a Google Cloud express key.

[Gemini key management](https://ai.google.dev/gemini-api/docs/api-key)

### [Q] Groq

1. Sign in to [GroqCloud API Keys](https://console.groq.com/keys). Select the team and project for this CLI.
2. Choose Create API Key, name it, set an expiry if offered and copy it. Ask the team owner if creation is unavailable.
3. Select an enabled [Groq model](https://console.groq.com/docs/models) and paste the key. Review project limits for rate errors.

[Groq quickstart](https://console.groq.com/docs/quickstart)

### [H] GitHub Copilot

1. Verify that your GitHub account has Copilot access and that your organization allows the CLI.
2. Open [fine-grained personal access tokens](https://github.com/settings/personal-access-tokens/new). Select your personal account as resource owner.
3. Set a name and short expiration. Keep repository access minimal. Under account permissions add Copilot Requests.
4. Generate and copy the token. Enter an available Copilot model and paste the token at the hidden prompt.
5. This integration starts the Copilot runtime. A repository-only token or a classic PAT will not provide the required permission.

[GitHub Copilot CLI authentication](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli)

### [A] Google Antigravity

1. This CLI uses the Antigravity SDK with Gemini Developer API authentication. Open [Google AI Studio](https://aistudio.google.com/apikey).
2. Select a project, create a Gemini API key and copy it. A browser session, IDE login or OAuth cookie is not required.
3. Leave Model ID blank for the SDK default or enter a supported model. Enter the Gemini key at the hidden prompt.
4. The local agent runtime uses a temporary workspace with tools disabled. Model requests still use the configured cloud account.

[Antigravity SDK authentication](https://antigravity.google/docs/sdk/authentication/)



## Menu controls

Highlight a row and press **?**. Help opens locally, without executing the row.
Use arrows or Page Up/Down to scroll. **/** searches, **Tab** or **N** moves to the next match,
**P** goes back, **C** toggles case and **R** toggles regular expressions. Close with Q or Esc.
In line mode enter **?** for the menu or **?B** for option B.

- `AI help` — Select a model provider, use H to diagnose, R to consult indexed guides or C to propose a change. Press ? on any provider before signing in.
- `Troubleshoot` — Explain a failure and include only sanitized evidence. Check the preview and approve SEND only if the content is safe to share.
- `Ground in guides` — Retrieve local guide excerpts. Choose L for LangGraph or Enter for the built-in sequence. Verify each citation in the guide.
- `Customize skill` — Choose a source file for review. SEND requests a proposal. DRAFT saves the suggestion outside Git without applying it.
- `SSH Linux` — Connect to the target over SSH. Check the host fingerprint independently. Discovery and later actions run on that machine.
- `SSH with a specific` — Choose an existing local login key and verify the host. The private key stays on the workstation.
- `This machine` — Run on the computer named in the row. Confirm this is the intended host before continuing.
- `Set up` — Open a prerequisite skill on the intended machine. Recheck the original skill after returning.
- `Discover` — Check installed tools and paths. Review the target and trust each executable before running version checks.
- `Check versions` — Run version queries against the tools found on PATH. Resolve unexpected paths first.
- `Check project` — Inspect project inputs and tool availability before generating files.
- `Choose project folder` — Select a trusted project root. Later previews and outputs use that directory.
- `Preview` — Review the proposed output and target. Check for conflicts and obtain approval before the separate write step.
- `Write previewed` — Save the reviewed draft to the selected project. Check the proposed paths and keep a backup before approval.
- `Verify last saved` — Check saved outputs against recorded checksums. Investigate missing or changed files before publishing.
- `Read full workflow` — Open the skill instructions including verification, recovery and prerequisites.
- `Read workflow` — Read the operating procedure, review safety requirements and locate the rollback instructions.
- `Save displayed summary` — Export the last report to a new JSON file after SAVE. Review the destination and sensitivity of the summary.
- `Resume` — Return to a saved selection or target. Review defaults and renew approvals before making changes.
- `Forget` — Clear the indicated local defaults after checking pending changes. This does not revoke service credentials.
- `Toggle concise` — Turn brief diagnostic output on or off for this session.
- `Logs` — Open the latest local log read-only. F lists files, / searches and Q closes the viewer.
- `Open log viewer` — Browse filtered diagnostic records. F selects another file. Nothing is sent to the AI provider.
- `Local logs` — Read events from this machine. Remote logs may be held separately on the target.
- `API explorer` — Inspect available endpoints and scopes. Verify the service and account before authorizing changes.
- `REST API explorer` — Choose the method, route and parameters. Inspect read results before approving a state change.
- `Next page` — Fetch or display the next set of entries. A list may change between requests.
- `Previous page` — Return to the preceding results without executing an item.
- `Previous step` — Revisit a completed step. Existing build receipts are reused.
- `Next completed step` — Move forward through recorded steps without submitting another build.
- `Open skill` — Start the selected tool and exit it to return to this walkthrough.
- `Ask AI` — Open the assistant with the current step as context. You can review the prompt before transmission.
- `Mark reviewed` — Record your review in this walkthrough and advance. Verify operational results independently.
- `Read session logs` — Review the selected skill's recorded events. Use F to select a file and Q to return.
- `Browse agentic-devops` — Open the linked DevOps catalog. Exit it to return to the current SDLC phase.
- `Back` — Return to the previous menu. Leaving a menu does not undo operations already submitted.
- `Return` — Close the current view and return to its caller. Remote work may still be running.
- `Exit` — Leave this CLI. Check the status of any pending work before trying it again.
- `Main menu` — Go to the top-level menu. Review any unfinished operations before restarting.
- `Connected service` — Return to the current connection's operation list without selecting a new target.

## DevOps actions

- `Verify AWS account` - Compare the returned account and region with the intended deployment environment before checking a stack.
- `Check CloudFormation` - Supply the stack name in the verified region. Investigate rollback or failed states in stack events.
- `Verify Azure subscription` - Compare the active tenant and subscription with your environment before choosing a resource group.
- `Check resource group` - Look up the selected group in the active subscription. Verify name and permissions if unavailable.
- `Verify Google Cloud` - Check the active project ID before looking up services or resources.
- `Count enabled` - Read the enabled service list for the selected project. A count alone cannot confirm individual API permissions.
- `Review Dockerfile` - Select the project containing the Dockerfile. Check whether sensitive files are excluded from the build context.
- `Inspect local image` - Choose an existing image and review runtime defaults before starting a container.
- `Verify context` - Confirm the cluster and namespace before relying on access checks.
- `Summarize deployment` - Compare ready replicas to desired replicas. Check events for pending or failing pods.
- `Count static` - Choose an INI inventory. Dynamic inventory sources require separate verification.
- `Review playbook` - Check rollout controls and task markers in the selected playbook before any live run.
- `Review module` - Look for Terraform configuration and state handling. Verify the backend separately before applying.
- `Check formatting` - Report formatting differences for review. Source files stay unchanged.
- `Inventory project` - Find build manifests to identify the tools required for local development.
- `Check Compose` - Verify development tool availability on the selected host before bringing up services.
- `Evaluate request` - Use request and failure counts from the same time window as your service objective.
- `Check Prometheus` - Validate local rule syntax with promtool before deploying alert changes.
- `Check Linux disk` - Read available storage and memory on this host. Compare with expected workload needs.
- `Check a systemd` - Enter the service unit to inspect. Review the journal if the unit has failed.
- `Estimate VM` - Reserve resources for the host before estimating how many guests will fit.
- `Review host CPU` - Check available capacity before planning a VM size or storage allocation.
- `Summarize an existing` - Choose a Trivy JSON report. Confirm it covers the current artifact before relying on the findings.
- `Summarize Checkov` - Select a Checkov JSON report. Compare failed and skipped checks with your release policy.
- `Check Vault` - Inspect version metadata for a KV v2 path. Verify rotation dates without sharing secret values.
- `Review SOPS` - Inspect encryption markers. Verify access and coverage separately before committing a file.
- `Review workflow permissions` - Inspect Actions event triggers and token permissions before permitting untrusted contributions.
- `Preview a local` - Review the planned repository layout and destination before creating any files.
- `Preview or publish a new` - Check the GitHub owner, visibility and proposed files before authorizing publication.
- `Check owner` - Verify the intended account or organization and check whether the requested repository name is available.
- `GitHub wiki` - Inspect local pages, check links and preview changes before publishing.
- `Inventory pages` - Review wiki pages and assets before selecting files to publish.
- `Check index drift` - Compare the page inventory with the index to find missing or stale references.
- `Review affected pages` - Use the last checkpoint to narrow review to recently changed pages.
- `Check wiki links` - Find broken targets and naming conflicts before synchronization.
- `Preview or publish wiki` - Review the proposed wiki changes and destination before approving a remote update.
- `GitLab CI` - Review GitLab pipeline configuration or browse GitLab API operations.
- `Review pipeline triggers` - Inspect which events run the pipeline and what included templates contribute.
- `Check deployment safeguards` - Verify protected deployment conditions before permitting a release.
- `GitHub REST` - Select a GitHub API operation and verify its scope before submitting a request.
- `GitLab.com REST` - Use a GitLab token with permissions for the selected project and operation.
- `Bitbucket Cloud` - Generate or reuse a Jenkins deploy key. Register only the public key for the intended Bitbucket repository.
- `Unix - connect` - Sign in to the controller with an authorized operator. Confirm the host and Jenkins account before key setup.
- `Windows / any OS` - Review manual credential setup without connecting to a controller over SSH.
- `Accept the risk` - Remote HTTP exposes credentials to network observers. Choose HTTPS or a verified SSH tunnel instead.
- `Build a` - Select a job by folder or path, review parameters and confirm once. Track its queue item before retrying.
- `Browse jobs` - Open folders and page through jobs. Verify the full path and buildability before submitting.
- `Docker setup` - Check Docker on the actual build agent. Verify service account socket access separately.
- `Java setup` - Check the runtime and compiler on the host that runs the build. Compare versions with project requirements.
- `Python setup` - Check the interpreter on the execution host and verify the required environment.
- `Test CLI and local` - Verify client availability and access to the local Docker Engine as the current account.
- `Review or install` - Review package sources, required privileges and planned host changes before approval.
- `Review or start` - Inspect the inactive service before starting it. Existing containers may restart.
- `Read recovery` - Review rollback and verification steps before retrying an interrupted change.
- `Current account` - Check which Bitbucket account owns the active login before selecting a workspace.
- `My workspaces` - List workspaces visible to the current account. Use a workspace slug for repository queries.
- `Workspace repositories` - List repositories accessible in a workspace. Check pagination and token permissions for missing results.
- `Repository details` - Verify the workspace and repository slug before using other endpoints.
- `Branches` - List branch references in the selected repository to confirm the checkout target.
- `Commits` - Review repository history and identify the revision used by a build.
- `Pull requests` - List change requests for the repository and check their state.
- `Pipelines` - Review pipeline runs for the selected repository before investigating a failing build.
- `Repository access keys` - List registered deploy keys. Check the existing public key before adding another.
- `Webhooks` - Review configured event destinations before adding or modifying integrations.
- `Projects` - List project groupings for the workspace. Verify access before investigating missing repositories.

---

[GPL v3 only](../../../LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

## Shared code editor

Use `text_editor.code_view(title, name, buf, editable=True, git=True, saved=original)`
with a `text_editor.Buffer` and set its initial cursor position to zero. The caller owns
validation, file encoding, saving and Git actions. SAVE and GIT are requests to the caller.
Set working=True for immutable local snapshots to offer WORK navigation. Leave all
capabilities disabled for immutable remote previews. Keep portable script copies in sync.

## Saved sign-in and expiration

Resume restores connection details. You still confirm the destination and approve changes.
Use the vault only with a trusted local OS account. Programs running as you can use
your saved credentials. Anyone with access to the same OS account can do so too.

### SSH on Linux and Windows targets

1. Choose the target and review the host, port and account. For a new host choose
   normal SSH first and compare the fingerprint with trusted inventory. Use normal SSH
   for aliases, proxies, MFA and keyboard-interactive prompts, or K/V for a login key.
2. For a known direct host, answer **Y** to save a password. Enter keeps normal SSH.
   The encrypted route uses Git for Windows OpenSSH in Program Files or /usr/bin/ssh,
   skips SSH configuration aliases and requires an existing trusted host key.
   Enter the password only at the hidden prompt. A temporary encrypted handoff to
   OpenSSH is removed when the session closes. A successful login is required to
   keep the new password. No password goes in a URL, command, log or target history.
3. Next time, Enter uses the saved login for that exact host, port and user across
   both skill collections. **O** uses normal SSH, **N** replaces, **F** removes
   that shared password and **X** cancels. **F** in target selection clears only
   the target preference. A sudo or provider MFA challenge can still appear.

### Choosing a date

**Enter** accepts one calendar month. **Y** chooses one calendar year, the maximum.
Type a future date as `YYYY-MM-DD` or choose **C** for the calendar. **P** and **N**
move by month. Enter a day number to select it. **B** goes back and **X** cancels
at the date prompt. Short months use the last valid day for presets.

Reuse stops at local midnight at the start of the selected date. Existing sessions
are unaffected. An expired entry or an older entry without a date requires a new
login. Replace or forget that entry. Local expiry does not revoke a password,
token or public key on its server. Set provider expiry separately and revoke lost
credentials there. An earlier provider deadline or revocation takes precedence.

### HTTPS, API and AI logins

After verification, type **SAVE** when offered to keep a token. Skip to use it
once. At the vault prompt, **U** reuses, **N** replaces after verification, **O**
uses one-time input and **F** forgets. The vault lives on the machine running the
login under `~/.local/state/skill-cli-vault`. It requires Windows user DPAPI or
Linux systemd-creds with user encryption. If unavailable, use normal SSH or
one-time sign-in. Never paste a password or token into AI, shell history or logs.

Cloud CLI sessions, Git Credential Manager accounts, SSH agent keys loaded elsewhere,
service provisioning passwords and server-side CI credentials keep their own lifetimes.
A successful connection check does not grant deployment or write permission.

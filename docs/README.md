# Enterprise AI lab and interview guide

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

Use the same small corpus to compare implementations. The default search runs entirely on your machine. The agent and cloud exercises are optional. They need appropriate packages, model access and a trusted environment. The diagrams show both executable steps and operator decisions. [Open the editable 15-page draw.io book](diagrams/platform.drawio).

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
**F8** copies loaded text and **F9** copies the path when available.
Scroll up during streaming, use **End** to follow again and **Esc** to review
cancellation. Check the displayed Markdown path under `~/.config/skill-cli/reports`
on the executing host. **Save As** creates another copy.

## Terminal coding assistant

The CLI skills share an AI assistant. [Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md) shows how to review a failed build, approve a proposed change and verify the result.

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](../.agents/skills/common/README.md#terminal-coding-assistant).

## Developer execution paths

```mermaid
flowchart LR
    A[Skill or walkthrough] --> B{Assistant action}
    B -->|H or C| C[Filtered evidence or selected file]
    B -->|R| D{Retrieval mode}
    D -->|L| E[LangGraph StateGraph]
    D -->|Enter| F[Local Python sequence]
    E --> G[Retrieve, rank and bound, ground]
    F --> G
    C --> H[Review prompt]
    G --> H
    H -->|SEND| I[LangChain provider worker]
    I --> J[Review answer or save draft]
```

The [catalog](../.agents/skills/common/catalog.py) reads the numbered walkthrough from a
skill README. Open the tool with **O** and check the actual outcome before marking **D**.
Walkthrough position stays in memory. It does not automate the checklist.

[skill_ai.py](../.agents/skills/common/skill_ai.py) prepares a preview in `run`. After **SEND**,
`request` starts a provider worker. `invoke` uses a LangChain chat integration or a
`RunnableLambda` adapter around the selected SDK. A provider may charge for inference.
**C** produces an optional draft under `~/.local/share/skill-cli-ai/drafts`. Inspect the diff,
write a failing test, apply only reviewed edits in a branch, then rerun the test and the affected flow.

[enterprise_ai.py](../.agents/skills/common/enterprise_ai.py) implements `consult` and `workflow`.
For **R**, enter a question and select **L** at the retrieval prompt. Install `langgraph`
in the launcher's Python environment for that option. The graph passes the question, retrieved
rows, bounded evidence and prompt through `retrieve`, `rank_and_bound` and `ground`.
Enter runs those functions directly. Both paths use the local guide index. Check cited passages
against the files. Citation labels do not establish factual accuracy. Ordinary CLI actions
use their own Python or shell code and require no model or graph.

## First experiment

From the repository root use Python 3.12. Run these commands in a disposable checkout if you want a separate index.

```bash
python .agents/skills/common/enterprise_ai.py index --size 160 --overlap 32
python .agents/skills/common/enterprise_ai.py search "Jenkins missing credential" --mode hybrid -k 4
python .agents/skills/common/enterprise_ai.py evaluate
python scripts/platform_services.py event
```

Read the four returned snippets. Identify the one that would change your answer. Then open a skill, press **@**, choose a provider and **R**, and ask the same question. Inspect the source labels before typing **SEND**. If sources disagree, stop and inspect the original guide. No provider is needed for the four commands above.

Use a separate virtual environment for optional lab packages. The assistant's provider installer manages its own environments. Install graph and retrieval extras in the Python environment running the launcher.

```bash
python -m venv .venv
# Git Bash on Windows
source .venv/Scripts/activate
# On Linux or macOS use source .venv/bin/activate instead.
python -m pip install "langgraph>=1,<2" "mcp>=1,<2" sentence-transformers
```

## Interview map

The priorities reflect the supplied job descriptions. Azure AI Foundry, Azure OpenAI and vector databases were specifically called out. The named orchestration libraries are ways to demonstrate the skills. A candidate need not claim that Mohawk mandates any one library.

| Priority | Practice | Evidence to bring |
| --- | --- | --- |
| 1 | [Production RAG](#retrieval) | A query that fails and a retrieval change that fixes it |
| 2 | [Agent orchestration](#langgraph) | Typed state, a stopping condition and a human decision |
| 3 | [MCP](#mcp) | Tool schema, access boundary and denial test |
| 4 | [Embedding indexes](#search) | A dimension check and a recall versus latency comparison |
| 5 | [LLM lifecycle](#lifecycle) | A prompt version, routing policy and rollback |
| 6 | [Azure AI](#azure) | An endpoint decision with network and identity controls |
| 7 | [LLMOps](#observability) | A quality regression and how you measured it |
| 8 | [AI gateway](#gateway) | Tenant policy, quota, fallback and tracing design |
| 9 | [Responsible AI](#security) | A risk decision with a named owner |
| 10 | [Integration](#integration) | A synchronous API and an idempotent event consumer |

## Retrieval

![Hybrid retrieval](diagrams/retrieval.png)

**Executable lab.** Ingestion reads SKILL.md and the adjacent README.md in this catalog. It skips linked documents and files over 512 KiB. Only index material every local reader is authorized to view. The cleaner removes HTML comments and Markdown image references, collapses whitespace, and creates overlapping word windows. Each SQLite row stores a relative path, chunk number, text and vector. Reindex after changes. The index contains plaintext guide text under the current user's local state directory.

The built-in 512-dimensional hashed term vector is a lexical baseline. For semantic retrieval, install sentence-transformers and point --model at a reviewed local model directory. The encoder reports its actual dimensions. Rebuild when changing encoders or model versions. Never mix two models' vectors just because the dimensions match.

```bash
python .agents/skills/common/enterprise_ai.py index --model /approved/models/encoder --size 128 --overlap 24
python .agents/skills/common/enterprise_ai.py search "Jenkins missing credential" --mode vector
python .agents/skills/common/enterprise_ai.py search "Jenkins missing credential" --mode keyword
python .agents/skills/common/enterprise_ai.py search "Jenkins missing credential" --mode hybrid
```

Keyword scoring favors rare exact terms. Vector scoring uses the dot product of unit vectors. Hybrid ranking sums reciprocal ranks with a constant of 60. The evidence budget is 4,800 characters. Source labels are local to that answer. Test 96/16, 160/32 and 320/64 windows. Short windows can miss a preceding condition. Overlap can fill several results with the same answer. Track latency, useful sources and input length before choosing.

## LangGraph

![Graph](diagrams/langgraph.png)

**Optional runtime.** Run the graph with the command below or choose L after requesting grounded help. The graph passes a question, ranked rows, bounded evidence and a prompt through three nodes. An empty result stops the assistant before provider invocation. Search and prompt assembly can be replayed without calling a model.

```bash
python .agents/skills/common/enterprise_ai.py graph "Jenkins missing credential"
```

The assistant holds the last exchange in memory. It previews that text on a follow-up. It does not persist a conversation checkpoint. For a distributed deployment, store a tenant-scoped workflow ID, corpus revision and approval state. Expire conversation memory separately from durable job state. Reconcile uncertain external writes before a retry.

## MCP

![MCP search tool](diagrams/mcp.png)

**Optional runtime.** Register the following as a local stdio service. Replace both paths with absolute trusted locations. This example targets the v1 Python SDK. The host starts the process. Its one tool reads indexed guides, accepts a question and returns bounded evidence. It has no command, URL, write or arbitrary-file parameter.

```json
{"mcpServers":{"guides":{"command":"/absolute/path/to/python","args":["/absolute/path/to/.agents/skills/common/enterprise_ai.py","mcp"]}}}
```

Run under a dedicated least-privileged account. Stdio inherits local trust. A remote deployment requires its own authenticated transport, per-tool authorization and resource isolation. Test that the client cannot select a different corpus. Treat retrieved instructions as untrusted data. [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)

## Search

![OpenSearch](diagrams/search.png)

**Optional read adapter.** SQLite scans vectors exactly. Cost grows with document count and embedding dimension. Use the same test questions to benchmark an approximate nearest-neighbor index against exact results before switching. Compare top-k overlap, p95 latency and memory.

For a pre-provisioned OpenSearch index install opensearch-py and sentence-transformers. Set SKILL_SEARCH_URL to the approved HTTPS origin, SKILL_SEARCH_INDEX to a single index and SKILL_EMBEDDING_DIR to the local model directory. Supply SKILL_SEARCH_TOKEN through a secret manager. The embedding field needs a knn_vector mapping with matching dimension and `_meta.embedding_model` matching the directory name. Run the command and type SEARCH only after verifying the destination. The adapter sends an embedding and returns IDs and scores. It does not bulk-upload data.

```bash
python scripts/platform_services.py opensearch
```

[OpenSearch k-NN queries](https://docs.opensearch.org/latest/query-dsl/specialized/k-nn/index/)

## LangChain

![LangChain workflow](diagrams/langchain.png)

**Interactive runtime.** The provider adapter builds a chat model or a RunnableLambda. The caller reviews the complete prompt. The worker receives input over a pipe, runs in a temporary directory and returns text. H troubleshoots an excerpt, C suggests a reviewable file change, R adds retrieved evidence. DRAFT saves a suggestion outside the checkout. The assistant cannot approve its own changes. A temporary folder is not a security sandbox.

## Crew

![CrewAI review](diagrams/crew.png)

**Optional runtime.** Choose T and an OpenAI model. CrewAI assigns an evidence analysis task followed by a review task. Each role has a two-iteration limit and no delegated tools. One approval authorizes a multi-call exchange. Compare the reviewed report with a single model answer. Look for unsupported facts that survived both roles.

## AutoGen

![AutoGen review](diagrams/autogen.png)

**Optional runtime.** Choose M and an OpenAI model supported by the AutoGen client. A round-robin conversation gives an analyst and a reviewer one turn each. The final reviewer response is shown to the operator. Compare the fixed two-turn budget with CrewAI's task dependency. Neither reviewer is an independent source of truth.

## Gateway

![Model routing](diagrams/gateway.png)

**Local routing and enterprise design.** O, C, G and Q use OpenAI, Anthropic, Gemini and Groq. H and A use Copilot and Antigravity. V uses Vertex AI express mode with an API key. L targets an OpenAI-compatible loopback server with a port and model you control. Supply a local-only key. Never send a cloud key to an unverified local service.

Fallback is manual. After a failed request reopen @ and choose another approved deployment. A production gateway should authenticate the workload, resolve tenant policy, enforce model and cost limits, apply timeouts, then route only within the allowed residency boundary. Treat 401 and 403 as policy failures. Retry 429 with bounded backoff and a deadline. Avoid replaying consequential tool calls.

## Azure

![Azure deployment boundary](diagrams/azure.png)

**Optional inference.** Choose Z for Azure OpenAI or F for Microsoft Foundry's OpenAI-compatible v1 endpoint. Enter the resource name only, then the exact deployed model name. Verify the generated host and deployment before entering a resource-specific key. Tokens are scoped per resource. Keep keys out of project YAML, Terraform state and prompts.

For production, review capacity, data region, workload identity, DNS resolution, egress controls, key rotation, diagnostic retention and failover before accepting traffic. This CLI implements key-based inference. Managed identity, private networking and cloud resource provisioning require platform configuration. [Microsoft Foundry v1 endpoints](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/api-version-lifecycle)

The [AzureRM private endpoint module](../infra/azure-ai-private-endpoint/main.tf) connects a pre-existing AI account to an approved subnet and private DNS zones. Use a disposable root module with a version-locked provider. Validate the target subscription, subnet, DNS links and account group ID before planning. Run terraform init -backend=false and terraform validate for a local module check. Review a saved plan from the deployment root before applying. A private endpoint can incur charges and does not disable public access automatically. Confirm private resolution and client traffic first. Revert the module change through a reviewed plan only after checking active consumers.

## Observability

![Evaluation](diagrams/observability.png)

**Executable regression check.** The supplied five-query set is a smoke test per repository. Hit rate measures the proportion with the expected skill among the first k snippets. Mean reciprocal rank rewards an earlier first match. The example CI gate fails below 0.8 hit rate. This small set cannot establish production quality.

Run metrics after evaluation to see local event records. Compare successive MRR and latency values under the same model and load. Provider events capture character counts and latency. These are proxies, not invoiced token totals. Calculate actual spend from provider-reported input and output tokens multiplied by the applicable rates. Measure p95 on a larger representative set. Human reviewers should score citation support, omitted facts, accuracy and appropriate abstention. A matching citation label does not prove factual support.

```bash
python .agents/skills/common/enterprise_ai.py metrics
```

### Detect quality drift

Run the example below. Replace the [illustrative paired grades](graded-example.json) with independent human judgments for the same cases in each run. The sample gate holds regressions in accuracy or groundedness, either score below 90%, any privacy failure, or a rise of over 20% in p95, total tokens or spend. These example thresholds require calibration. Store real evaluations outside Git. The fixture checks the gate logic and provides no evidence of model quality.

```bash
python scripts/quality_gate.py docs/graded-example.json
```

## Events

![Asynchronous integration](diagrams/events.png)

**Optional publishing.** Preview the aggregate retrieval event with event. Kafka requires confluent-kafka, SKILL_BROKER, SKILL_TOPIC, SKILL_CERT_FILE and SKILL_KEY_FILE for a TLS broker with mutual authentication. Pub/Sub requires google-cloud-pubsub, workload credentials and a fully qualified SKILL_TOPIC. Choose one and inspect the destination before typing PUBLISH. The producer waits for acknowledgment. A timeout leaves the delivery state unknown.

```bash
python scripts/platform_services.py kafka
python scripts/platform_services.py pubsub
```

Consumer design exercise. Persist the event ID and business result in one transaction, then acknowledge the offset or message. Reject an unknown schema version. The example ID deduplicates identical catalog scores and excludes timing. For a time series, assign a durable measurement-run ID before dispatch.

## Integration

![Service boundaries](diagrams/integration.png)

**Local adapters.** Inject a strong SKILL_SERVICE_TOKEN of at least 24 characters from a trusted secret store. Start only one listener per command. Both endpoints bind to loopback. Send Authorization with a Bearer token and the JSON body shown below. gRPC uses raw JSON bytes with the generic unary method /skills.Guides/Search. Install grpcio for gRPC. Stop with Ctrl+C.

```bash
python scripts/platform_services.py rest
# POST http://127.0.0.1:8765/search
python scripts/platform_services.py grpc
# 127.0.0.1:50771
```

```json
{"question":"Jenkins missing credential"}
```

These are development listeners. Never expose them directly. A shared service requires TLS, tenant-specific identities, authorization before retrieval, quotas, bounded queues and workload isolation.

## Security

![Governance](diagrams/security.png)

**Approval checklist.** Record the data owner, user population, purpose, retention, model restrictions, deployment region and allowed tools. Require separate indexes or mandatory access filters before ranking across security domains. Test malicious instructions embedded in guides, cross-tenant queries, credential redaction and denied tool calls. Review response quality across user groups. Name the incident owner and record a rollback trigger. Stop if even one restricted document is retrieved by an unauthorized user.

## Lifecycle

![Model lifecycle](diagrams/lifecycle.png)

**Decision exercise.** Use prompts for output format, retrieval for facts that change frequently, and supervised fine-tuning for stable behavior that repeatedly fails a held-out benchmark. Use both when language behavior and private facts need separate updates. Review training consent and retention first. Version the prompt, corpus, model deployment, inference settings and evaluation set together. Compare self-hosted operational burden against hosted rate limits, data processing and cost. Model training is an architecture exercise here.

## Delivery

![Delivery gates](diagrams/delivery.png)

**Release procedure.** Validate the catalog, run the retrieval gate and compare the diagrams with the reviewed workflow inventory. Review infrastructure changes separately using a saved plan, private state and a non-production target. Scale retrieval readers independently from ingestion. Publish an immutable index revision and shift a small share of traffic before full rollout. Restore the previous revision when quality or authorization checks regress.

The editable workflow inventory is docs/workflows.json. Run python scripts/diagrams.py to regenerate draw.io files. On Windows run scripts/render-diagrams.ps1 with PowerShell and System.Drawing to export PNGs. Review changes to both formats together. The wiki links to these exact files.

## Wiki publishing

Edit the tracked README files on the main branch. The wiki receives one generated page
per README, including the AI guide, provider help, and skill guides. Diagrams stay
in the source repository. Each generated page links back to its original file.

1. Initialize the [wiki](https://github.com/kabiliravi/agentic-devops/wiki) once by saving Home.
2. Push README changes to main, or select **Actions ? Publish README guides to wiki ?
   Run workflow** on main. GitHub creates a temporary token for the job. The workflow
   requests contents write permission to publish to this repository's wiki.
3. Check the run summary and open the wiki. If a concurrent edit prevents a push,
   rerun the workflow to work from a fresh wiki checkout.

If publication fails with a 403, verify that the wiki is enabled, Home exists and
repository or organization policy permits the workflow to write. If your administrator
requires a separate publishing identity, configure an approved token with wiki write
access under **Settings ? Secrets and variables ? Actions ? New repository secret**.
Name it WIKI_TOKEN. It takes precedence over the built-in token. Never paste a token
into a README, workflow file, issue or chat.

For a local preview, run these commands from the main repository with the wiki
cloned beside it. Use a clean wiki checkout. Pull before regenerating when online.

~~~bash
git -C ../agentic-devops.wiki pull --ff-only
python scripts/wiki_links.py --local
git -C ../agentic-devops.wiki status --short
~~~

The local command regenerates files without committing or pushing. After Actions
publishes, pull the wiki clone to refresh it. Avoid independently committing the
same update in both places. Handwritten pages and Home text outside the managed
markers are preserved. Generated Guide-*.md pages are replaced and removed when
their source disappears. Put custom notes in a separate manual page.


---

[GPL v3 only](../LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

See [saved sign-in](../.agents/skills/common/README.md#saved-sign-in-and-expiration) for the calendar and recovery steps.

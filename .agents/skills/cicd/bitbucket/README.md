# Bitbucket Cloud

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

## Guided review and run history

At the action menu press **7** to review an action. Choose **H** for help,
**B** to back out or **C** to continue with the usual checks and approvals.
**8** lists recorded actions and **9** opens the latest. **Z** opens session logs.
A selection records intent. Verify the outcome before repeating a change.

In a full terminal, press **A** in the viewer to prepare an AI draft with the
path and evidence. Use **/sources** to add text files or public HTTPS sources.
Review the request with **Ctrl+O**, then **E** to edit or **S** to send.
**F8** copies loaded text and **F9** copies the path when available.
Scroll up during streaming, use **End** to follow again and **Esc** to review
cancellation. Check the displayed Markdown path under `~/.config/skill-cli/reports`
on the executing host. **Save As** creates another copy.

## Terminal coding assistant

[Troubleshoot a Jenkins Docker build with the AI assistant](https://github.com/kabiliravi/agentic-sdlc-skill-pack/blob/main/docs/jenkins-ai-repair/README.md).

Submit `/agent` in AI chat for reviewed workspace actions, or run `assistant --help` from a configured terminal. See the [setup, provider, safety and resume guide](../../common/README.md#terminal-coding-assistant).

## REST explorer

Open **E** in Bitbucket or in Jenkins Git access. Ctrl+R also opens the explorer from Bitbucket.
Run `python scripts/cli.py --api` from this folder for direct access.
Use an [Atlassian account API token](https://id.atlassian.com/manage-profile/security/api-tokens)
and account email. Grant the minimum required scopes, set an expiry and revoke unused tokens.
Use the same repository default to reuse its encrypted login or enter `-` for account-only defaults.
The default pre-fills prompts. The token's grants determine actual access.
Use U to change login. A successful read enables the encrypted save offer.

Try this read-only example with a disposable repository. Choose D, confirm workspace and slug,
leave the query blank, then choose B for branches. Use N for more results.
K checks access key metadata. The main menu L shows key fingerprints.
Use S to search [Atlassian's OpenAPI catalog](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
by group, method or path. M accepts a documented path after `/2.0` if the catalog is offline.
For example, enter GET and `/repositories/{workspace}/{repo_slug}/pullrequests`.
Use an optional query such as `{"pagelen":10}`. Keep secrets out of paths and queries.

Only JSON and empty bodies are supported. Binary downloads, raw logs, redirects and multipart
uploads are outside this interface. Output is a limited field summary. Treat it as private.
A successful GET is required before writes. Confirm the method and path after checking inputs,
permissions, cost, backups and rollback. After a write, read the affected resource and use Y
to acknowledge the result. This is operator verification. A response alone cannot confirm
a completed build or deployment. Never retry an interrupted write without inspection.
Restore from a verified backup or use a documented inverse operation where available.
Deletion and external effects may be irreversible. T returns to the caller.

## SSH access for one repository

![SSH access for one repository workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Workspace and repository slug.
2. Check key label and scope.
3. Derive public key fingerprint.
4. List Bitbucket access keys.
5. Approve registration if absent.
6. Compare fingerprints on readback.

Stop if this label belongs to another key. A repository key grants read access to that repository.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For bitbucket, what evidence should I gather before I proceed from "Derive public key fingerprint" to "List Bitbucket access keys"? How can I verify the result of "Compare fingerprints on readback"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **bitbucket** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Derive public key fingerprint.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Compare fingerprints on readback.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

At the hidden JSON prompt enter `/edit` to compose a visible, nonsecret request body. Ctrl+O accepts the buffer. The existing request approval still applies.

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

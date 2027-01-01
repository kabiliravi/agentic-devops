# Python interpreter readiness

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Python interpreter readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Guided review and run history

Use the Python-based catalog entry or run `python scripts/cli.py` and choose **L** for local setup. **P** checks Python. Native bootstrap scripts and remote bootstrap remain Python-free.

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

## Walk through the task

1. Choose local or SSH host.
2. Identify operating system.
3. Find supported interpreter.
4. Check version and TLS.
5. Review bootstrap when needed.
6. Repeat interpreter checks.

Use an isolated environment for model packages. Avoid changing a system-managed interpreter.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For python, what evidence should I gather before I proceed from "Find supported interpreter" to "Check version and TLS"? How can I verify the result of "Repeat interpreter checks"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **python** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Find supported interpreter.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Repeat interpreter checks.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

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

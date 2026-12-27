# GitHub, Actions, wiki and GitLab CI

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabilriavi%40gmail.com)

Run `sh start.sh` or `start.bat`. Choose the machine that holds your checkout.
Credentials entered over SSH belong to the selected machine. Use only trusted hosts.

| Key | Operation |
|---|---|
| A | Inspect Actions permissions, triggers and pinned references |
| B | Preview a repository scaffold and optionally create it locally |
| U | Preview a new scaffold and create the repository with GitHub CLI after approval |
| N | Check GitHub owner and repository name with Bash and gh in a full checkout |
| W | [Wiki inventory and index checks](wiki-README.md), [setup and publishing scripts](wiki-SKILL.md) |
| E | Browse GitHub repositories, branches, pull requests, issues and workflow runs |
| L | [GitLab CI](gitlab-README.md) trigger and deployment checks or GitLab.com API |
| P | Review the operating plan and recovery instructions |

**W ? U** previews a wiki update from a clean matching checkout. Use a full local installation
with Bash, Git and GitHub CLI for publishing. Verify the Git or gh identity separately from the
API token. Review files and permissions, keep a recovery copy and confirm the exact destination.
Do not retry an interrupted publication until you check both destinations.

API browsing uses read-only requests. Use a least-privilege personal token at the hidden prompt.
Verify the signed-in identity and repository before acting. Each provider has a separate vault entry.
Use N/P for pages and Esc to return. Scaffolding and wiki publication have separate approval steps.

## Review a GitHub workflow

![Review a GitHub workflow workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Select local workflow YAML.
2. Identify trigger events.
3. Inspect token permissions.
4. Review action references.
5. Preview repository scaffold separately.
6. Check protected release paths.

Trace permissions per job. Require review for publishing from trusted refs.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For github, what evidence should I gather before I proceed from "Inspect token permissions" to "Review action references"? How can I verify the result of "Check protected release paths"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **github** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Inspect token permissions.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Check protected release paths.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

## Menu help

Highlight a row and press **?** to read its guide. Scroll with arrows or Page Up/Down,
search with **/** and return with **Q** or Esc. For [provider keys and menu controls](../../common/README.md),
open **@**, highlight a provider and press **?** before signing in.

---

[LGPL v3 or later](../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../COPYING) · [**Donate Now**](https://www.paypal.com/donate/?business=kabilriavi%40gmail.com)

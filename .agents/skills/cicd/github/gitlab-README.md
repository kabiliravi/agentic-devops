# Review GitLab pipeline policy

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabilriavi%40gmail.com)

![Review GitLab pipeline policy workflow](assets/gitlab_workflow.png)

[Editable draw.io source](assets/gitlab_workflow.drawio) | [Skill instructions](gitlab-SKILL.md)

## Walk through the task

1. Select CI YAML.
2. Inspect pipeline triggers.
3. Trace templates and includes.
4. Identify deployment jobs.
5. Check approval boundaries.
6. Verify protected environments.

A static marker cannot prove a runner is protected. Check effective settings in GitLab.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For github, what evidence should I gather before I proceed from "Trace templates and includes" to "Identify deployment jobs"? How can I verify the result of "Verify protected environments"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **github** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Trace templates and includes.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Verify protected environments.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

---

[LGPL v3 or later](../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../COPYING) · [**Donate Now**](https://www.paypal.com/donate/?business=kabilriavi%40gmail.com)

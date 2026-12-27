# Wiki publication review

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Wiki publication review workflow](assets/wiki_workflow.png)

[Editable draw.io source](assets/wiki_workflow.drawio) | [Skill instructions](wiki-SKILL.md)

## Walk through the task

1. Choose a trusted checkout.
2. Read wiki source configuration.
3. Inventory pages and assets.
4. Check generated indexes.
5. Review links and staged changes.
6. Publish only approved pages.

The classic checker expects a wiki source tree. This repository uses the separate link-only index described in the root guide.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For github, what evidence should I gather before I proceed from "Inventory pages and assets" to "Check generated indexes"? How can I verify the result of "Publish only approved pages"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **github** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Inventory pages and assets.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Publish only approved pages.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

---

[LGPL v3 or later](../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../COPYING) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

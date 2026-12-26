# Wiki publication review

![Wiki publication review workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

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

> For github-wiki-sync, what evidence should I gather before I proceed from "Inventory pages and assets" to "Check generated indexes"? How can I verify the result of "Publish only approved pages"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

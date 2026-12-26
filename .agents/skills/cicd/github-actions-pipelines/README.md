# Review a GitHub workflow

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

> For github-actions-pipelines, what evidence should I gather before I proceed from "Inspect token permissions" to "Review action references"? How can I verify the result of "Check protected release paths"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

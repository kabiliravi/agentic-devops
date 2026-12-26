# Secret rotation readiness

![Secret rotation readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose Vault or SOPS.
2. Select metadata location.
3. Read rotation metadata.
4. Inspect encryption markers.
5. Identify overdue review.
6. Plan rotation and recovery.

Never paste secret values. Confirm service consumers before changing an active key.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For secrets-management, what evidence should I gather before I proceed from "Read rotation metadata" to "Inspect encryption markers"? How can I verify the result of "Plan rotation and recovery"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

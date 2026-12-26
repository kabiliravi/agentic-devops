# AWS account verification

![AWS account verification workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Enter expected account and region.
2. Query caller identity.
3. Compare actual account ID.
4. Select CloudFormation stack.
5. Read current stack state.
6. Review drift before a change.

Stop on a mismatched account. A successful stack status alone does not prove absence of drift.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For aws-infra, what evidence should I gather before I proceed from "Compare actual account ID" to "Select CloudFormation stack"? How can I verify the result of "Review drift before a change"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

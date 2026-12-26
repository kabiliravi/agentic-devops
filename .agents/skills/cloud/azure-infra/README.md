# Azure resource verification

![Azure resource verification workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose tenant and subscription.
2. Read Azure account record.
3. Match IDs and enabled status.
4. Choose a resource group.
5. Query provisioning state.
6. Review location and access policy.

Before a Foundry deployment confirm region, model capacity and private endpoint resolution separately.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For azure-infra, what evidence should I gather before I proceed from "Match IDs and enabled status" to "Choose a resource group"? How can I verify the result of "Review location and access policy"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

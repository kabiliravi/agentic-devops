# Infrastructure review

![Infrastructure review workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose module directory.
2. Identify Terraform or OpenTofu.
3. Inspect backend markers.
4. Check formatting without writes.
5. Review sensitive state handling.
6. Plan separately with approval.

Treat plans and state as sensitive. Confirm workspace and lock ownership before applying.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For terraform-opentofu, what evidence should I gather before I proceed from "Inspect backend markers" to "Check formatting without writes"? How can I verify the result of "Plan separately with approval"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

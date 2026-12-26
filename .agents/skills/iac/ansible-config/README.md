# Review an Ansible rollout

![Review an Ansible rollout workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Select static inventory.
2. Count groups and hosts.
3. Choose playbook.
4. Inspect task markers.
5. Review rollout limits.
6. Plan a scoped check run.

Inventory counts cannot validate dynamic targets. Confirm resolved hosts before any real task.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For ansible-config, what evidence should I gather before I proceed from "Choose playbook" to "Inspect task markers"? How can I verify the result of "Plan a scoped check run"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

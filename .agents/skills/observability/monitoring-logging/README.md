# Service reliability review

![Service reliability review workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Enter requests and failures.
2. Set the reliability objective.
3. Compute remaining error budget.
4. Select Prometheus rules.
5. Validate syntax with promtool.
6. Review alert actionability.

Compare a consistent observation window. A good average can hide a severe short outage.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For monitoring-logging, what evidence should I gather before I proceed from "Compute remaining error budget" to "Select Prometheus rules"? How can I verify the result of "Review alert actionability"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

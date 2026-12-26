# Kubernetes workload readiness

![Kubernetes workload readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Confirm cluster context.
2. Choose namespace.
3. Check authorization.
4. Select deployment.
5. Compare ready and desired pods.
6. Review rollout health.

A wrong context is a stop condition. Check events and probe failures before considering a rollout.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For kubernetes-ops, what evidence should I gather before I proceed from "Check authorization" to "Select deployment"? How can I verify the result of "Review rollout health"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

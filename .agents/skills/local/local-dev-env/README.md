# Local development readiness

![Local development readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Select project directory.
2. Inventory manifest types.
3. Check container tooling.
4. Discover Compose and cluster tools.
5. Compare project prerequisites.
6. Choose missing dependency setup.

Inspect volume mounts and ports before starting services. Discovery alone does not launch a stack.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For local-dev-env, what evidence should I gather before I proceed from "Check container tooling" to "Discover Compose and cluster tools"? How can I verify the result of "Choose missing dependency setup"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

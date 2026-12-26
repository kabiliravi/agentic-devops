# Python interpreter readiness

![Python interpreter readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose local or SSH host.
2. Identify operating system.
3. Find supported interpreter.
4. Check version and TLS.
5. Review bootstrap when needed.
6. Repeat interpreter checks.

Use an isolated environment for model packages. Avoid changing a system-managed interpreter.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For python, what evidence should I gather before I proceed from "Find supported interpreter" to "Check version and TLS"? How can I verify the result of "Repeat interpreter checks"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

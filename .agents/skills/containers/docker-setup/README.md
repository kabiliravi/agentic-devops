# Docker readiness on a build agent

![Docker readiness on a build agent workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Identify actual executor.
2. Discover CLI and engine.
3. Test local socket access.
4. Classify missing tool or denial.
5. Review install or service action.
6. Retest as the build account.

A working CLI and daemon do not prove that Jenkins can access the socket. Review privilege impact before changing groups.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For docker-setup, what evidence should I gather before I proceed from "Test local socket access" to "Classify missing tool or denial"? How can I verify the result of "Retest as the build account"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

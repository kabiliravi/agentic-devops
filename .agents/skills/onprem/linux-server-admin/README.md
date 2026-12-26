# Linux host diagnostics

![Linux host diagnostics workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Confirm target machine.
2. Inspect disk use.
3. Review memory headroom.
4. Select a systemd unit.
5. Read unit state.
6. Investigate failures before restart.

Use timestamps and service logs to separate a resource constraint from a process failure.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For linux-server-admin, what evidence should I gather before I proceed from "Review memory headroom" to "Select a systemd unit"? How can I verify the result of "Investigate failures before restart"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

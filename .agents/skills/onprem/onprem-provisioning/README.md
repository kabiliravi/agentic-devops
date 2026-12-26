# Host capacity planning

![Host capacity planning workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Collect host capacity.
2. Set reserved headroom.
3. Define guest CPU demand.
4. Define guest memory demand.
5. Compare limiting resources.
6. Review placement feasibility.

Check storage latency and failover headroom before accepting a capacity estimate.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For onprem-provisioning, what evidence should I gather before I proceed from "Define guest CPU demand" to "Define guest memory demand"? How can I verify the result of "Review placement feasibility"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

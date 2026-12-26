# Google Cloud project verification

![Google Cloud project verification workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose project identifier.
2. Resolve active account.
3. Read project metadata.
4. Match selected project.
5. Count enabled services.
6. Review Vertex prerequisites.

Confirm the precise API and regional quota before inference. A service count alone cannot prove access.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For gcp-infra, what evidence should I gather before I proceed from "Read project metadata" to "Match selected project"? How can I verify the result of "Review Vertex prerequisites"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

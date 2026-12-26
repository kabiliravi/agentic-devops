# Review GitLab pipeline policy

![Review GitLab pipeline policy workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Select CI YAML.
2. Inspect pipeline triggers.
3. Trace templates and includes.
4. Identify deployment jobs.
5. Check approval boundaries.
6. Verify protected environments.

A static marker cannot prove a runner is protected. Check effective settings in GitLab.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For gitlab-ci-pipelines, what evidence should I gather before I proceed from "Trace templates and includes" to "Identify deployment jobs"? How can I verify the result of "Verify protected environments"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

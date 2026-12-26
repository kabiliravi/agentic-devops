# Diagnose a failed checkout

![Diagnose a failed checkout workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Choose controller and job.
2. Read exact build and console.
3. Match URL and credential ID.
4. Check folder and parent stores.
5. Review HTTPS token or SSH key.
6. Verify on a new build.

If the same repository already succeeded, reuse that credential where appropriate. Check agent access separately from the controller.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For jenkins, what evidence should I gather before I proceed from "Match URL and credential ID" to "Check folder and parent stores"? How can I verify the result of "Verify on a new build"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

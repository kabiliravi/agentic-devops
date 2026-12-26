# SSH access for one repository

![SSH access for one repository workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Workspace and repository slug.
2. Check key label and scope.
3. Derive public key fingerprint.
4. List Bitbucket access keys.
5. Approve registration if absent.
6. Compare fingerprints on readback.

Stop if this label belongs to another key. A repository key grants read access to that repository.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For bitbucket, what evidence should I gather before I proceed from "Derive public key fingerprint" to "List Bitbucket access keys"? How can I verify the result of "Compare fingerprints on readback"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

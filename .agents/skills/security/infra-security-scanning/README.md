# Review existing scan reports

![Review existing scan reports workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Identify report producer.
2. Open Trivy or Checkov JSON.
3. Validate report structure.
4. Summarize gate counts.
5. Compare policy thresholds.
6. Document remediation owner.

A missing or malformed report is not a clean scan. Verify scanner coverage and freshness.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For infra-security-scanning, what evidence should I gather before I proceed from "Validate report structure" to "Summarize gate counts"? How can I verify the result of "Document remediation owner"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

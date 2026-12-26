# JDK readiness

![JDK readiness workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## Walk through the task

1. Identify execution host.
2. Discover Java and compiler.
3. Inspect Maven or Gradle markers.
4. Compare required JDK version.
5. Review installation if missing.
6. Verify java and javac.

The agent service may use a different PATH from an interactive shell. Check both runtimes.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For java, what evidence should I gather before I proceed from "Inspect Maven or Gradle markers" to "Compare required JDK version"? How can I verify the result of "Verify java and javac"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

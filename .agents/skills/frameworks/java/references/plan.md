# Java verification plan

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

Run H twice and check the versions agree. If javac is missing, locate a full JDK
and check PATH in a new terminal. Review JAVA_HOME independently if using shims.

Run P on a directory containing pom.xml or build.gradle.kts. Only marker presence
is inspected. Nested modules require separate checks. Cancel with /back in redirected input.

Run T twice. Each run compiles Probe.java with annotation processing disabled and
runs Probe with only the temporary directory on the class path. Expect JAVA_OK each time.
Each child process has a 20 second timeout. No project dependencies are downloaded.

From this skill directory run `python -B -m unittest discover -s scripts`.

## Installer coverage

D searches PATH, JAVA_HOME and common vendor directories. Missing commands may still be installed
elsewhere. I checks the selected major before calling the package manager. Availability depends
on the OS release and configured repositories. If a package is unavailable, use a vendor-supported
installer and reopen the terminal. Confirm D detects the target and H and T use it.
Package transactions are mocked in tests. No package installation is required for a probe.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)

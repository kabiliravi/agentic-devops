# Java verification plan

Run H twice and check the versions agree. If javac is missing, locate a full JDK
and check PATH in a new terminal. Review JAVA_HOME independently if using shims.

Run P on a directory containing pom.xml or build.gradle.kts. Only marker presence
is inspected. Nested modules require separate checks. Cancel with /back in redirected input.

Run T twice. Each run compiles Probe.java with annotation processing disabled and
runs Probe with only the temporary directory on the class path. Expect JAVA_OK each time.
Each child process has a 20 second timeout. No project dependencies are downloaded.

From this skill directory run `python -B -m unittest discover -s scripts`.

"""Local Java diagnostics. Never build user projects."""
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from setup_jdk import inventory, install
from runtime import Jump, UI

MARKERS = {
    "Maven": ("pom.xml",),
    "Gradle": ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"),
    "Maven wrapper": ("mvnw", "mvnw.cmd"),
    "Gradle wrapper": ("gradlew", "gradlew.bat"),
    "Java sources": ("src/main/java", "src/test/java"),
}


def inspect_project(root):
    if not root.is_dir():
        raise ValueError("Enter an accessible project directory.")
    return [label for label, paths in MARKERS.items()
            if any((root / name).exists() for name in paths)]


def run(executable, args, folder):
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in {"JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS",
                                "JDK_JAVAC_OPTIONS", "CLASSPATH"}}
    result = subprocess.run([executable, *args], cwd=folder, env=env, timeout=20,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=True)
    return result.stdout.decode("utf8", "replace").strip()


def verify(smoke=False, expected=None):
    tools = {}
    versions = []
    with tempfile.TemporaryDirectory(prefix="java-check-") as tmp:
        for name in ("java", "javac"):
            path = shutil.which(name)
            if not path:
                raise ValueError(f"Missing {name}. Add a trusted JDK bin directory to PATH.")
            tools[name] = str(Path(path).absolute())
            output = run(tools[name], ["-version"], tmp)
            match = re.search(r'(?m)^(?:openjdk version "|java version "|javac )([0-9._+-]+)', output)
            if not match:
                raise ValueError(f"Cannot identify {name}. Check the JDK on PATH.")
            version = match[1]
            print(name, version)
            versions.append(version.removeprefix("1.").split(".")[0].split("-")[0])
        if versions[0] != versions[1]:
            raise ValueError("Different major versions. Put one JDK first on PATH.")
        if expected and versions[0] != expected:
            raise ValueError("Active Java differs. Set JAVA_HOME and PATH, reopen the terminal and use T.")
        home = os.getenv("JAVA_HOME")
        if home:
            for name, path in tools.items():
                candidate = Path(home) / "bin" / Path(path).name
                if not candidate.is_file() or not candidate.samefile(path):
                    print("Warning: JAVA_HOME differs from PATH for", name)
        else:
            print("JAVA_HOME unset. Using PATH.")
        if smoke:
            (Path(tmp) / "Probe.java").write_text(
                'class Probe { public static void main(String[] args) { System.out.println("JAVA_OK"); } }',
                encoding="ascii")
            run(tools["javac"], ["-proc:none", "-d", ".", "Probe.java"], tmp)
            if run(tools["java"], ["-cp", ".", "Probe"], tmp) != "JAVA_OK":
                raise ValueError("Unexpected probe output. Check your JDK installation.")
            print("JAVA_OK")


def main():
    ui = UI("java")
    print("Local host", platform.node(), platform.system(), platform.machine())
    actions = [("D", "?", "Discover JDKs, prerequisites and build tools"),
               ("I", "+", "Review or install a JDK"),
               ("H", "\U0001f50d", "Check JDK on PATH"),
               ("P", "\U0001f4c1", "Inspect project markers"),
               ("T", "\U0001f9ea", "Compile and run temporary Java probe")]
    while True:
        try:
            last = ui.data.get("action")
            extra = [("R", "\u21bb", "Resume " + last)] if last in ("H", "P", "T") else []
            action = ui.menu("Java", actions + extra + [("F", "\u232b", "Forget last action")], root=True)
            if action == "F":
                if ui.data.get("pending"):
                    print("Use I to reconcile pending installation first.")
                    continue
                ui.data.clear()
                ui.state.unlink(missing_ok=True)
                continue
            if action == "R":
                action = last
            ui.remember("action", action)
            if action == "D":
                inventory()
            elif action == "I":
                if ui.data.get("pending"):
                    inventory()
                    print("Previous installation uncertain. Check package status and running installers.")
                    if ui.ask("Type REVIEWED after reconciling the previous attempt") == "REVIEWED":
                        ui.remember("pending", "")
                    continue
                install(ui, verify)
            elif action == "P":
                folder = ui.ask("Project directory").strip()
                if not folder:
                    raise ValueError("Provide a project directory.")
                print(", ".join(inspect_project(Path(folder).expanduser())) or "No known markers at this level.")
            else:
                verify(action == "T")
            ui.event("completed")
        except Jump:
            continue
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            ui.event("failed")
            print(str(exc) if type(exc) is ValueError else
                  f"{type(exc).__name__}. Check JDK and directory permissions.")
            print("Inspect package status before retrying." if ui.data.get("pending") else "Choose the action again to retry.")


if __name__ == "__main__":
    try:
        from target import select_target
        select_target(__file__, main)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")

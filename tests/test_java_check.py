"""Step 4.5's check of Java (`java_problem` in its main.py), which its tests, `npm test` and the planted bugs rely on.

PySpark needs Java 17 or later. The check runs `java -version` of the Java that PySpark would start: `bin/java` in
JAVA_HOME when JAVA_HOME is set, the `java` on PATH when it is not. These tests give it stand-in Java programs, small
shell scripts that print what a real `java -version` prints, so they need no Java of a given version.
"""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

COURSE = Path(__file__).resolve().parents[1] / "course"
STEP = COURSE / "exercises" / "48"

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in Java programs are shell scripts")


def step_main() -> ModuleType:
    spec = importlib.util.spec_from_file_location("step_48_main_for_java", STEP / "solution" / "main.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stand_in_java(folder: Path, version: str) -> Path:
    """A folder with bin/java that prints `version` as Java does, on stderr."""
    java = folder / "bin" / "java"
    java.parent.mkdir(parents=True)
    java.write_text(f"#!/bin/sh\necho 'openjdk version \"{version}\" 2026-10-20' >&2\n", encoding="utf-8")
    java.chmod(0o755)
    return folder


def test_the_major_version_is_read_with_java_8s_old_form():
    main = step_main()
    assert main.java_major('openjdk version "21.0.13.1" 2026-11-17') == 21
    assert main.java_major('openjdk version "17" 2021-09-14') == 17
    assert main.java_major('java version "1.8.0_412"') == 8
    assert main.java_major("Picked up JAVA_TOOL_OPTIONS: -Dx=1") is None


@posix_only
@pytest.mark.parametrize("version", ["17.0.2", "21.0.5"])
def test_java_17_or_later_in_java_home_passes(tmp_path: Path, version: str):
    home = stand_in_java(tmp_path / "jdk", version)
    assert step_main().java_problem({"JAVA_HOME": str(home), "PATH": "/nonexistent"}) is None


@posix_only
@pytest.mark.parametrize(("version", "major"), [("11.0.24", 11), ("1.8.0_412", 8)])
def test_an_older_java_is_refused_with_its_version_and_adoptium(tmp_path: Path, version: str, major: int):
    home = stand_in_java(tmp_path / "jdk", version)
    problem = step_main().java_problem({"JAVA_HOME": str(home), "PATH": "/nonexistent"})
    assert problem is not None and f"is Java {major}." in problem and "https://adoptium.net/" in problem


@posix_only
def test_the_java_on_path_is_checked_when_java_home_is_not_set(tmp_path: Path):
    home = stand_in_java(tmp_path / "jdk", "11.0.24")
    problem = step_main().java_problem({"PATH": str(home / "bin")})
    assert problem is not None and "is Java 11." in problem


@posix_only
def test_a_java_that_does_not_answer_is_named_instead_of_waited_for(tmp_path: Path):
    # A stand-in Java that hangs: the check gives up after `seconds` (10 by default) and says so, so a learner sees
    # the message, not a test run that waits until the workshop stops it.
    java = tmp_path / "jdk" / "bin" / "java"
    java.parent.mkdir(parents=True)
    java.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    java.chmod(0o755)
    problem = step_main().java_problem({"JAVA_HOME": str(tmp_path / "jdk"), "PATH": "/usr/bin:/bin"}, seconds=0.5)
    assert problem is not None and "did not answer within 0.5 s" in problem and "https://adoptium.net/" in problem


def test_the_check_waits_10_seconds_by_default():
    assert step_main().JAVA_ANSWER_SECONDS == 10


def test_a_java_home_that_points_at_a_removed_java_is_named(tmp_path: Path):
    problem = step_main().java_problem({"JAVA_HOME": str(tmp_path / "removed-jdk"), "PATH": "/nonexistent"})
    assert problem is not None and "removed-jdk, which holds no bin/java" in problem and "adoptium" in problem


def test_no_java_at_all_is_named(tmp_path: Path):
    problem = step_main().java_problem({"PATH": str(tmp_path)})
    assert problem is not None and "no Java was found" in problem and "https://adoptium.net/" in problem


def test_the_steps_that_need_java_are_the_ones_that_check_it():
    # `npm test`, `npm run help` and the planted bugs read config.java.steps; each such step's tests check Java.
    steps = json.loads((COURSE / "package.json").read_text(encoding="utf-8"))["config"]["java"]["steps"]
    checking = sorted(
        path.parent.parent.name
        for path in (COURSE / "exercises").glob("*/solution/test_main.py")
        if "java_problem" in path.read_text(encoding="utf-8")
    )
    assert steps == checking == ["48"]

import { chmodSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { JAVA_ANSWER_MS, javaConfig, javaMajor, javaProblem } from "./java.mjs";

// A stand-in for spawnSync: `java -version` prints its version on stderr, as Java does.
const java = (version) => () => ({ status: 0, stdout: "", stderr: `openjdk version "${version}" 2026-10-20\nOpenJDK Runtime Environment\n` });
const missing = () => ({ error: Object.assign(new Error("spawnSync java ENOENT"), { code: "ENOENT" }) });

describe("java", () => {
  it("reads the major version, with Java 8's old 1.x form", () => {
    expect(javaMajor('openjdk version "21.0.13.1" 2026-11-17')).toBe(21);
    expect(javaMajor('openjdk version "17" 2021-09-14')).toBe(17);
    expect(javaMajor('java version "1.8.0_412"')).toBe(8);
    expect(javaMajor("Picked up JAVA_TOOL_OPTIONS: -Dx=1\nno version here")).toBeNull();
  });

  it("passes Java 17 or later on PATH", () => {
    expect(javaProblem({ env: {}, run: java("17.0.2") })).toBeNull();
    expect(javaProblem({ env: {}, run: java("21.0.5") })).toBeNull();
  });

  it("refuses Java 11 and Java 8, with the version found and Adoptium", () => {
    expect(javaProblem({ env: {}, run: java("11.0.24") })).toMatch(/is Java 11\. Install a free Java 17 or 21 from https:\/\/adoptium\.net\//);
    expect(javaProblem({ env: {}, run: java("1.8.0_412") })).toMatch(/is Java 8\./);
  });

  it("says when there is no Java at all", () => {
    expect(javaProblem({ env: {}, run: missing })).toMatch(/no Java was found\. Install .*adoptium/);
  });

  it("names a JAVA_HOME that points at a removed Java, and does not fall back to PATH", () => {
    let ran = false;
    const problem = javaProblem({ env: { JAVA_HOME: "/opt/removed-jdk" }, exists: () => false, run: () => ((ran = true), java("21")()) });
    expect(problem).toMatch(/JAVA_HOME is \/opt\/removed-jdk, which holds no bin\/java/);
    expect(ran).toBe(false);
  });

  it("runs the Java in JAVA_HOME when it is set", () => {
    const seen = [];
    const run = (command) => (seen.push(command), java("21.0.5")());
    expect(javaProblem({ env: { JAVA_HOME: "/opt/jdk-21" }, exists: () => true, run, platform: "linux" })).toBeNull();
    expect(seen).toEqual(["/opt/jdk-21/bin/java"]);
  });

  it("gives `java -version` 10 seconds to answer by default", () => {
    let options;
    javaProblem({ env: {}, run: (command, args, given) => ((options = given), java("21")()) });
    expect(JAVA_ANSWER_MS).toBe(10000);
    expect(options.timeout).toBe(10000);
    expect(options.killSignal).toBe("SIGKILL");
  });

  it.skipIf(process.platform === "win32")("names a Java that hangs instead of waiting for it", () => {
    // A stand-in Java, a shell script that sleeps: spawnSync stops it after timeoutMs, and the check names the wait.
    const folder = mkdtempSync(join(tmpdir(), "java-hangs-"));
    try {
      writeFileSync(join(folder, "java"), "#!/bin/sh\nexec sleep 30\n");
      chmodSync(join(folder, "java"), 0o755);
      const problem = javaProblem({ env: { PATH: `${folder}:/usr/bin:/bin` }, timeoutMs: 300 });
      expect(problem).toMatch(/`java -version` did not answer within 0\.3 s\. Install .*adoptium/);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });

  it.skipIf(process.platform === "win32")("stops a Java that ignores SIGTERM, within the limit", () => {
    // A stand-in Java that ignores the polite stop (SIGTERM): the check sends SIGKILL, which no program can ignore,
    // so it answers soon after timeoutMs instead of waiting the full 30 s. An ignored signal stays ignored after exec.
    const folder = mkdtempSync(join(tmpdir(), "java-ignores-term-"));
    try {
      writeFileSync(join(folder, "java"), '#!/bin/sh\ntrap "" TERM\nexec sleep 30\n');
      chmodSync(join(folder, "java"), 0o755);
      const started = Date.now();
      const problem = javaProblem({ env: { PATH: `${folder}:/usr/bin:/bin` }, timeoutMs: 300 });
      expect(problem).toMatch(/`java -version` did not answer within 0\.3 s\./);
      expect(Date.now() - started).toBeLessThan(5000);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });

  it("reads the steps that need Java from the course's package.json", () => {
    expect(javaConfig(fileURLToPath(new URL("..", import.meta.url)))).toEqual({ minVersion: 17, steps: ["48"] });
  });
});

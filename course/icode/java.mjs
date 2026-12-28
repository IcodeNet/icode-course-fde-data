// Java, which PySpark runs on (step 4.5). `npm run setup` does not install it, so `npm run help`, the doctor and
// `npm test` each check it the way step 4.5's tests do (`java_problem` in that step's main.py): the Java that PySpark
// would start, `bin/java` in JAVA_HOME when JAVA_HOME is set and the `java` on PATH when it is not, must run
// `java -version` and be the minimum version or later. It only looks: it installs, changes and deletes nothing.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

export const ADOPTIUM = "https://adoptium.net/";

/** The steps that need Java and the minimum version, from `config.java` in the course's package.json, or null. */
export function javaConfig(root) {
  const java = JSON.parse(readFileSync(join(root, "package.json"), "utf8")).config?.java;
  return java ? { minVersion: Number(java.minVersion), steps: java.steps.map(String) } : null;
}

/** The major version in what `java -version` prints: 21 for `version "21.0.5"`, 8 for `version "1.8.0_412"`. */
export function javaMajor(text) {
  const found = /version "(\d+)(?:\.(\d+))?/.exec(text ?? "");
  if (!found) return null;
  const first = Number(found[1]);
  return first === 1 && found[2] !== undefined ? Number(found[2]) : first;
}

// How long `java -version` may take before the check gives up on it: a real Java answers in well under a second.
export const JAVA_ANSWER_MS = 10000;

/**
 * Null when Java `minVersion` or later runs; otherwise what is wrong and how to fix it. `run` and `exists` are
 * spawnSync and existsSync unless a test passes others. A Java that does not answer within `timeoutMs` (10 seconds)
 * is stopped with SIGKILL, which a program cannot ignore, and reported as such, so `npm run help`, the doctor and
 * `npm test` never hang on it.
 */
export function javaProblem({ minVersion = 17, env = process.env, run = spawnSync, exists = existsSync, platform = process.platform, timeoutMs = JAVA_ANSWER_MS } = {}) {
  const install = `Install a free Java 17 or 21 from ${ADOPTIUM}, then run \`java -version\` to check it.`;
  const needs = `PySpark needs Java ${minVersion} or later`;
  let java = "java";
  if (env.JAVA_HOME) {
    java = join(env.JAVA_HOME, "bin", platform === "win32" ? "java.exe" : "java");
    if (!exists(java)) return `${needs}. JAVA_HOME is ${env.JAVA_HOME}, which holds no bin/java (was that Java removed?). Point JAVA_HOME at a Java ${minVersion} or later, or unset it. ${install}`;
  }
  const result = run(java, ["-version"], { encoding: "utf8", windowsHide: true, env, timeout: timeoutMs, killSignal: "SIGKILL" });
  if (result.error?.code === "ENOENT" && !env.JAVA_HOME) return `${needs}, and no Java was found. ${install}`;
  if (result.error?.code === "ETIMEDOUT") return `${needs}, and \`${java} -version\` did not answer within ${timeoutMs / 1000} s. ${install}`;
  const major = javaMajor(`${result.stderr ?? ""}${result.stdout ?? ""}`);
  if (result.error || result.status !== 0 || major === null) return `${needs}, and \`${java} -version\` printed no version. ${install}`;
  if (major < minVersion) return `${needs}, and ${java} is Java ${major}. ${install}`;
  return null;
}

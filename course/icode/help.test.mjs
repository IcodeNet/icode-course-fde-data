import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { atLeast, render, steps } from "./help.mjs";

function course({ python = false, model, java = false } = {}) {
  const root = mkdtempSync(join(tmpdir(), "icode-help-"));
  const requires = python ? { tool: "Python", minVersion: "3.11", installUrl: "https://www.python.org/downloads/" } : { tool: "Node.js" };
  const modules = [{ title: "Module 4 · SQL, dbt and PySpark", exercises: [{ steps: ["40"] }, { steps: ["42"] }, { steps: ["48"] }] }];
  writeFileSync(join(root, "course.json"), JSON.stringify({ title: "A course", tracks: [{ id: "one", requires }], modules }));
  const config = { ...(model && { localModel: model }), ...(java && { java: { minVersion: 17, steps: ["48"] } }) };
  writeFileSync(
    join(root, "package.json"),
    JSON.stringify({ engines: { node: ">=22.13.0" }, config, scripts: { ...(python && { "setup:python": "x" }), ...(model && { "local-model": "x" }) } }),
  );
  return root;
}
const installed = (versions) => (command) => (versions[command] ? { status: 0, stdout: versions[command] + "\n" } : { error: new Error("ENOENT") });
const ollama = (...names) => async () => ({ json: async () => ({ models: names.map((name) => ({ name })) }) });
const closed = async () => {
  throw new Error("refused");
};
const all = { git: "git version 2.50.0", python3: "Python 3.12.4" };

describe("help", () => {
  it("compares versions as numbers", () => {
    expect(atLeast("Python 3.9.1", "3.11")).toBe(false);
    expect(atLeast("v22.13.0", "22.13.0")).toBe(true);
    expect(atLeast(null, "3.11")).toBe(false);
  });

  it("sends a new learner to the first missing step", async () => {
    const root = course({ python: true });
    const text = render(await steps({ root, node: "v24.0.0", run: installed({ git: all.git }), fetchImpl: closed, exists: () => false }));
    expect(text).toContain("Next: Python 3.11 or later. Install it from https://www.python.org/downloads/");
    expect(text).not.toContain("npm start");
  });

  it("asks for setup when a part of the course is missing", async () => {
    const root = course({ python: true });
    const { list } = await steps({ root, node: "v24.0.0", run: installed(all), fetchImpl: closed, exists: (path) => !path.includes("pytest") });
    expect(list.at(-1)).toMatchObject({ state: "to do", command: "npm run setup" });
  });

  it("ends with npm start when only the optional model is missing", async () => {
    const root = course({ python: true, model: "llama3.2" });
    const text = render(await steps({ root, node: "v24.0.0", run: installed(all), fetchImpl: closed, exists: () => true }));
    expect(text).toContain("[optional] Ollama and the model llama3.2");
    expect(text).toContain("Next: run `npm start`");
  });

  it("knows the course's model from another size of it", async () => {
    const root = course({ model: "llama3.2" });
    const state = async (name) => (await steps({ root, run: installed(all), fetchImpl: ollama(name), exists: () => true })).list.at(-1).state;
    expect(await state("llama3.2:latest")).toBe("done");
    expect(await state("llama3.2:1b")).toBe("optional");
  });

  it("takes the first Python that is new enough, as the set-up does", async () => {
    const root = course({ python: true });
    const { list } = await steps({ root, run: installed({ git: all.git, python3: "Python 3.9.6", python: "Python 3.12.4" }), fetchImpl: closed, exists: () => true });
    expect(list[2]).toMatchObject({ state: "done", found: "Python 3.12.4" });
  });

  it("does not send a learner who has Ollama to download it again", async () => {
    const root = course({ model: "llama3.2" });
    const text = render(await steps({ root, run: installed(all), fetchImpl: closed, exists: () => true }));
    expect(text).toContain("https://ollama.com/download (skip this if you already have it)");
  });

  it("shows Java as optional for the PySpark step, by its step number, and done when Java 17 or later runs", async () => {
    const root = course({ java: true });
    const versions = (java) => (command, args) =>
      command.endsWith("java") ? (java ? { status: 0, stdout: "", stderr: `openjdk version "${java}" 2026-10-20\n` } : { error: Object.assign(new Error("ENOENT"), { code: "ENOENT" }) }) : installed(all)(command, args);
    const state = async (java) => (await steps({ root, run: versions(java), fetchImpl: closed, exists: () => true, env: {} })).list.find((step) => step.command === "java -version");
    expect(await state("21.0.5")).toMatchObject({ state: "done", title: "Java 17 or later, for step 4.3 (PySpark)" });
    const old = await state("11.0.24");
    expect(old.state).toBe("optional");
    expect(old.why).toContain("is Java 11");
    const none = render(await steps({ root, run: versions(null), fetchImpl: closed, exists: () => true, env: {} }));
    expect(none).toContain("[optional] Java 17 or later, for step 4.3 (PySpark)");
    expect(none).toContain("https://adoptium.net/");
    // `npm run doctor` prints a one-line summary without its warnings; `npm run doctor:python` shows the Java line.
    expect(none).toContain("`npm run doctor:python` checks it too");
    expect(none).toContain("Next: run `npm start`");
  });

  it("finds a JAVA_HOME that points at a removed Java", async () => {
    const root = course({ java: true });
    const { list } = await steps({ root, run: installed(all), fetchImpl: closed, exists: (path) => !path.includes("removed-jdk"), env: { JAVA_HOME: "/opt/removed-jdk" } });
    expect(list.find((step) => step.command === "java -version").why).toContain("JAVA_HOME is /opt/removed-jdk");
  });

  it("shows no Python or model step in a course that needs neither", async () => {
    const { list } = await steps({ root: course(), run: installed(all), fetchImpl: closed, exists: () => true });
    expect(list.map((step) => step.title)).toEqual(["Node.js 22.13.0 or later", "Git", "The course's own files"]);
  });
});

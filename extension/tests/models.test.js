import test from "node:test";
import assert from "node:assert/strict";
import {
  validateProfile,
  validateProject,
  validateTemplate,
  parseExportPayload,
} from "../js/models.js";
import { createApiAdapter } from "../js/api-adapter.js";

test("profile validation removes unknown values and trims text", () => {
  const profile = validateProfile({
    name: "  Alice  ",
    role: "  Developer ",
    workAreas: ["Game", "Unknown", "Game"],
    tools: ["Unity", "NoTool", "Unity"],
  });
  assert.deepEqual(profile, {
    name: "Alice",
    role: "Developer",
    workAreas: ["Game"],
    tools: ["Unity"],
  });
});

test("project and template validation require names", () => {
  assert.equal(validateProject({ name: "   " }), null);
  assert.equal(validateTemplate({ name: "" }), null);
  assert.equal(validateProject({
    name: "Elven Archive",
    workAreas: ["Game"],
    tools: ["Unity"],
  }).name, "Elven Archive");
});

test("export parser validates format, version and bounded arrays", () => {
  const payload = parseExportPayload(JSON.stringify({
    format: "repository-guardian-local-export",
    version: 1,
    profile: { name: "Alice", role: "", workAreas: [], tools: [] },
    projects: [{ name: "One", workAreas: [], tools: [] }],
    templates: [{ name: "Template", workAreas: [], tools: [] }],
  }));
  assert.equal(payload.projects.length, 1);
  assert.equal(payload.templates.length, 1);

  assert.throws(
    () => parseExportPayload(JSON.stringify({ format: "other", version: 1 })),
    /not a Repository Guardian local export/,
  );
  assert.throws(
    () => parseExportPayload("{"),
    /not valid JSON/,
  );
});

test("disabled API adapter never returns request success", async () => {
  const adapter = createApiAdapter();
  assert.equal(adapter.status, "disabled");
  await assert.rejects(
    adapter.request("https://example.com/api"),
    /intentionally disabled/,
  );
});

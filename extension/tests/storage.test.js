import test from "node:test";
import assert from "node:assert/strict";
import { createStorage } from "../js/storage.js";

test("storage adapter supports Promise-style browser APIs", async () => {
  const values = new Map([["rg.profile", { name: "Asha" }]]);
  const browserStorage = {
    async get(keys) {
      const result = {};
      for (const key of keys) {
        if (values.has(key)) result[key] = values.get(key);
      }
      return result;
    },
    async set(next) {
      for (const [key, value] of Object.entries(next)) values.set(key, value);
    },
    async remove(keys) {
      for (const key of keys) values.delete(key);
    },
  };
  globalThis.browser = { storage: { local: browserStorage } };
  try {
    const storage = createStorage(browserStorage);
    await storage.saveProfile({ name: "Lira", role: "" });
    const state = await storage.load();
    assert.equal(state.profile.name, "Lira");
  } finally {
    delete globalThis.browser;
  }
});

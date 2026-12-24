export const STORAGE_KEYS = {
  profile: "rg.profile",
  preferences: "rg.preferences",
  projects: "rg.projects",
  templates: "rg.templates",
};

export const DEFAULT_PREFERENCES = {
  theme: "forest",
  onboardingComplete: false,
};

export const DEFAULT_PROFILE = {
  name: "",
  role: "",
  workAreas: [],
  tools: [],
};

export function createStorage(adapter = globalThis.chrome?.storage?.local) {
  if (!adapter) {
    throw new Error("Chrome local storage is unavailable.");
  }

  async function get(keys) {
    return new Promise((resolve, reject) => {
      try {
        adapter.get(keys, (result) => {
          const error = globalThis.chrome?.runtime?.lastError;
          if (error) reject(new Error(error.message));
          else resolve(result);
        });
      } catch (error) {
        reject(error);
      }
    });
  }

  async function set(values) {
    return new Promise((resolve, reject) => {
      try {
        adapter.set(values, () => {
          const error = globalThis.chrome?.runtime?.lastError;
          if (error) reject(new Error(error.message));
          else resolve();
        });
      } catch (error) {
        reject(error);
      }
    });
  }

  async function remove(keys) {
    return new Promise((resolve, reject) => {
      try {
        adapter.remove(keys, () => {
          const error = globalThis.chrome?.runtime?.lastError;
          if (error) reject(new Error(error.message));
          else resolve();
        });
      } catch (error) {
        reject(error);
      }
    });
  }

  return {
    async load() {
      const data = await get([
        STORAGE_KEYS.profile,
        STORAGE_KEYS.preferences,
        STORAGE_KEYS.projects,
        STORAGE_KEYS.templates,
      ]);
      return {
        profile: data[STORAGE_KEYS.profile] ?? DEFAULT_PROFILE,
        preferences: { ...DEFAULT_PREFERENCES, ...(data[STORAGE_KEYS.preferences] ?? {}) },
        projects: data[STORAGE_KEYS.projects] ?? [],
        templates: data[STORAGE_KEYS.templates] ?? [],
      };
    },
    saveProfile(profile) {
      return set({ [STORAGE_KEYS.profile]: profile });
    },
    savePreferences(preferences) {
      return set({ [STORAGE_KEYS.preferences]: preferences });
    },
    saveProjects(projects) {
      return set({ [STORAGE_KEYS.projects]: projects });
    },
    saveTemplates(templates) {
      return set({ [STORAGE_KEYS.templates]: templates });
    },
    saveAll(state) {
      return set({
        [STORAGE_KEYS.profile]: state.profile,
        [STORAGE_KEYS.preferences]: state.preferences,
        [STORAGE_KEYS.projects]: state.projects,
        [STORAGE_KEYS.templates]: state.templates,
      });
    },
    clearWorkspace() {
      return remove([
        STORAGE_KEYS.profile,
        STORAGE_KEYS.preferences,
        STORAGE_KEYS.projects,
        STORAGE_KEYS.templates,
      ]);
    },
  };
}

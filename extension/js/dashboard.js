import { createStorage, DEFAULT_PROFILE, DEFAULT_PREFERENCES } from "./storage.js";
import {
  WORK_AREAS,
  TOOLS,
  createId,
  cleanText,
  validateProfile,
  validateProject,
  validateTemplate,
  parseExportPayload,
} from "./models.js";

const storage = createStorage();
const main = document.querySelector("#dashboard-main");
let state = null;
let activeView = "overview";
let selectedProjectId = null;

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = String(value ?? "");
  return element.innerHTML;
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme === "elderwood" ? "elderwood" : "forest";
}

async function initialize() {
  state = await storage.load();
  state.profile = validateProfile(state.profile) ?? DEFAULT_PROFILE;
  state.preferences = { ...DEFAULT_PREFERENCES, ...(state.preferences ?? {}) };
  state.projects = state.projects.map(validateProject).filter(Boolean);
  state.templates = state.templates.map(validateTemplate).filter(Boolean);
  setTheme(state.preferences.theme);
  document.querySelector("#profile-name").textContent =
    state.profile.name || "Local workspace";

  if (!state.preferences.onboardingComplete) {
    renderOnboarding();
  } else {
    render(activeView);
  }

  document.querySelectorAll(".nav-item").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      activeView = button.dataset.view;
      render(activeView);
    });
  });
}

function pageHeading(title, subtitle, action = "") {
  return `
    <header class="page-heading">
      <div><h1>${escapeHtml(title)}</h1><p>${escapeHtml(subtitle)}</p></div>
      ${action}
    </header>
  `;
}

function render(view) {
  if (view === "projects") renderProjects();
  else if (view === "templates") renderTemplates();
  else if (view === "settings") renderSettings();
  else renderOverview();
}

function renderOverview() {
  main.innerHTML = `
    ${pageHeading(
      "Welcome to the archive",
      "A private, local workspace for project organization.",
      `<button class="button gold" data-action="new-project" type="button">New project</button>`,
    )}
    <section class="stat-row">
      <div class="summary-card"><strong>${state.projects.length}</strong><span>Active workspace records</span></div>
      <div class="summary-card"><strong>${state.templates.length}</strong><span>Reusable templates</span></div>
      <div class="summary-card"><strong>Local only</strong><span>No API or account required</span></div>
    </section>
    <section class="panel" style="margin-top:12px">
      <div class="panel-inner">
        <h2 style="margin-top:0;font-family:Georgia,serif">Quick start</h2>
        <p class="empty-copy">Create a project directly or begin from a reusable template. Data remains in this browser profile.</p>
        <div class="entity-actions">
          <button class="button primary" data-action="new-project" type="button">Create project</button>
          <button class="button" data-action="new-template" type="button">Create template</button>
        </div>
      </div>
    </section>
  `;
  bindGlobalActions();
}

function renderOnboarding() {
  document.querySelectorAll(".nav-item").forEach((item) => item.disabled = true);
  main.innerHTML = `
    ${pageHeading("Local setup", "Choose only the areas and tools relevant to you.")}
    <form id="onboarding-form" class="panel panel-inner">
      <div class="field-grid">
        <div class="field">
          <label for="profile-name-input">Display name</label>
          <input id="profile-name-input" name="name" maxlength="80" value="${escapeHtml(state.profile.name)}" autocomplete="name">
        </div>
        <div class="field">
          <label for="profile-role">Role</label>
          <input id="profile-role" name="role" maxlength="80" value="${escapeHtml(state.profile.role)}" placeholder="Developer, artist, tester...">
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Work areas</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, state.profile.workAreas)}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Tools</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, state.profile.tools)}</div>
        </fieldset>
      </div>
      <div class="form-actions">
        <button class="button primary" type="submit">Save local profile</button>
      </div>
    </form>
  `;
  document.querySelector("#onboarding-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    state.profile = validateProfile({
      name: form.get("name"),
      role: form.get("role"),
      workAreas: form.getAll("workAreas"),
      tools: form.getAll("tools"),
    });
    state.preferences.onboardingComplete = true;
    await storage.saveProfile(state.profile);
    await storage.savePreferences(state.preferences);
    document.querySelector("#profile-name").textContent = state.profile.name || "Local workspace";
    document.querySelectorAll(".nav-item").forEach((item) => item.disabled = false);
    renderOverview();
  });
}

function checkboxes(name, choices, selected) {
  return choices.map((choice) => `
    <label>
      <input type="checkbox" name="${escapeHtml(name)}" value="${escapeHtml(choice)}"
        ${selected.includes(choice) ? "checked" : ""}>
      <span>${escapeHtml(choice)}</span>
    </label>
  `).join("");
}

function bindGlobalActions() {
  document.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.action === "new-project") renderProjectForm();
      if (button.dataset.action === "new-template") renderTemplateForm();
    });
  });
}

function renderProjects() {
  main.innerHTML = `
    ${pageHeading(
      "Projects",
      "Local project records with no file-system or remote access.",
      `<button class="button gold" data-action="new-project" type="button">New project</button>`,
    )}
    ${selectedProjectId ? renderProjectDetail(selectedProjectId) : `
      ${state.projects.length
        ? `<div class="card-grid">${state.projects.map(projectCard).join("")}</div>`
        : `<div class="panel panel-inner"><p class="empty-copy">No projects yet.</p><button class="button primary" data-action="new-project" type="button">Create first project</button></div>`}
    `}
  `;
  bindGlobalActions();
  document.querySelectorAll("[data-project-id]").forEach((button) => {
    button.addEventListener("click", () => {
      selectedProjectId = button.dataset.projectId;
      renderProjects();
    });
  });
  document.querySelectorAll("[data-project-archive]").forEach((button) => {
    button.addEventListener("click", async () => {
      const project = state.projects.find((item) => item.id === button.dataset.projectArchive);
      if (!project) return;
      project.status = project.status === "archived" ? "active" : "archived";
      project.updatedAt = new Date().toISOString();
      await storage.saveProjects(state.projects);
      renderProjects();
    });
  });
  document.querySelectorAll("[data-project-back]").forEach((button) => {
    button.addEventListener("click", () => {
      selectedProjectId = null;
      renderProjects();
    });
  });
}

function projectCard(project) {
  return `
    <article class="entity-card">
      <h3>${escapeHtml(project.name)}</h3>
      <p>${escapeHtml(project.description || "No description")}</p>
      <div class="tag-row">
        <span class="tag">${escapeHtml(project.engine || "General")}</span>
        <span class="tag">${escapeHtml(project.status)}</span>
      </div>
      <div class="entity-actions">
        <button class="button" type="button" data-project-id="${escapeHtml(project.id)}">View details</button>
      </div>
    </article>
  `;
}

function renderProjectDetail(id) {
  const project = state.projects.find((item) => item.id === id);
  if (!project) {
    selectedProjectId = null;
    return "";
  }
  return `
    <section class="panel panel-inner">
      <button class="button" data-project-back type="button">Back to projects</button>
      <div class="detail-grid" style="margin-top:16px">
        <div>
          <h2 style="margin-top:0;font-family:Georgia,serif">${escapeHtml(project.name)}</h2>
          <p class="empty-copy">${escapeHtml(project.description || "No description")}</p>
        </div>
        <dl>
          <dt>Status</dt><dd>${escapeHtml(project.status)}</dd>
          <dt>Engine</dt><dd>${escapeHtml(project.engine || "General")}</dd>
          <dt>Updated</dt><dd>${escapeHtml(project.updatedAt.slice(0, 10))}</dd>
        </dl>
      </div>
      <div class="tag-row">
        ${project.workAreas.map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
        ${project.tools.map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
      </div>
      <div class="form-actions">
        <button class="button" data-project-archive="${escapeHtml(project.id)}" type="button">
          ${project.status === "archived" ? "Restore" : "Archive"}
        </button>
      </div>
    </section>
  `;
}

function renderProjectForm(templateId = null) {
  const template = templateId
    ? state.templates.find((item) => item.id === templateId)
    : null;
  main.innerHTML = `
    ${pageHeading("Create project", "This record is stored locally in the extension.")}
    <form id="project-form" class="panel panel-inner">
      <div class="field-grid">
        <div class="field full">
          <label for="project-name">Project name</label>
          <input id="project-name" name="name" maxlength="100" required placeholder="My archive">
        </div>
        <div class="field full">
          <label for="project-description">Description</label>
          <textarea id="project-description" name="description" maxlength="500">${escapeHtml(template?.description ?? "")}</textarea>
        </div>
        <div class="field">
          <label for="project-engine">Engine or platform</label>
          <input id="project-engine" name="engine" maxlength="80" value="${escapeHtml(template?.engine ?? "")}" placeholder="Unity, Unreal, Web...">
        </div>
        <div class="field">
          <label for="project-template">Base template</label>
          <select id="project-template" name="templateId">
            <option value="">None</option>
            ${state.templates.map((item) => `<option value="${escapeHtml(item.id)}" ${item.id === templateId ? "selected" : ""}>${escapeHtml(item.name)}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="form-actions">
        <button class="button" data-action="cancel-project" type="button">Cancel</button>
        <button class="button primary" type="submit">Create project</button>
      </div>
    </form>
  `;
  document.querySelector("#project-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const projectTemplate = state.templates.find((item) => item.id === form.get("templateId"));
    const now = new Date().toISOString();
    const project = validateProject({
      id: createId("project"),
      name: form.get("name"),
      description: form.get("description"),
      engine: form.get("engine"),
      workAreas: projectTemplate?.workAreas ?? state.profile.workAreas,
      tools: projectTemplate?.tools ?? state.profile.tools,
      templateId: form.get("templateId") || null,
      status: "active",
      createdAt: now,
      updatedAt: now,
    });
    if (!project) return;
    state.projects.unshift(project);
    await storage.saveProjects(state.projects);
    selectedProjectId = project.id;
    activeView = "projects";
    document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === "projects"));
    renderProjects();
  });
  document.querySelector("[data-action='cancel-project']").addEventListener("click", () => render(activeView));
}

function renderTemplates() {
  main.innerHTML = `
    ${pageHeading(
      "Templates",
      "Reusable starting records for local projects.",
      `<button class="button gold" data-action="new-template" type="button">New template</button>`,
    )}
    ${state.templates.length
      ? `<div class="card-grid">${state.templates.map(templateCard).join("")}</div>`
      : `<div class="panel panel-inner"><p class="empty-copy">No templates yet.</p><button class="button primary" data-action="new-template" type="button">Create first template</button></div>`}
  `;
  bindGlobalActions();
  document.querySelectorAll("[data-use-template]").forEach((button) => {
    button.addEventListener("click", () => renderProjectForm(button.dataset.useTemplate));
  });
  document.querySelectorAll("[data-delete-template]").forEach((button) => {
    button.addEventListener("click", async () => {
      state.templates = state.templates.filter((item) => item.id !== button.dataset.deleteTemplate);
      await storage.saveTemplates(state.templates);
      renderTemplates();
    });
  });
}

function templateCard(template) {
  return `
    <article class="entity-card">
      <h3>${escapeHtml(template.name)}</h3>
      <p>${escapeHtml(template.description || "No description")}</p>
      <div class="tag-row">
        <span class="tag">${escapeHtml(template.engine || "General")}</span>
        ${template.workAreas.slice(0, 3).map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
      </div>
      <div class="entity-actions">
        <button class="button primary" type="button" data-use-template="${escapeHtml(template.id)}">Use template</button>
        <button class="button" type="button" data-delete-template="${escapeHtml(template.id)}">Delete</button>
      </div>
    </article>
  `;
}

function renderTemplateForm() {
  main.innerHTML = `
    ${pageHeading("Create template", "Reusable data only; this does not create or copy files.")}
    <form id="template-form" class="panel panel-inner">
      <div class="field-grid">
        <div class="field full">
          <label for="template-name">Template name</label>
          <input id="template-name" name="name" maxlength="100" required placeholder="Game project baseline">
        </div>
        <div class="field full">
          <label for="template-description">Description</label>
          <textarea id="template-description" name="description" maxlength="500"></textarea>
        </div>
        <div class="field full">
          <label for="template-engine">Engine or platform</label>
          <input id="template-engine" name="engine" maxlength="80" placeholder="Unity, Unreal, Web...">
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Work areas</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, [])}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Tools</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, [])}</div>
        </fieldset>
      </div>
      <div class="form-actions">
        <button class="button" data-action="cancel-template" type="button">Cancel</button>
        <button class="button primary" type="submit">Create template</button>
      </div>
    </form>
  `;
  document.querySelector("#template-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const now = new Date().toISOString();
    const template = validateTemplate({
      id: createId("template"),
      name: form.get("name"),
      description: form.get("description"),
      engine: form.get("engine"),
      workAreas: form.getAll("workAreas"),
      tools: form.getAll("tools"),
      createdAt: now,
      updatedAt: now,
    });
    if (!template) return;
    state.templates.unshift(template);
    await storage.saveTemplates(state.templates);
    activeView = "templates";
    document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === "templates"));
    renderTemplates();
  });
  document.querySelector("[data-action='cancel-template']").addEventListener("click", () => renderTemplates());
}

function renderSettings() {
  main.innerHTML = `
    ${pageHeading("Settings", "Profile, appearance, and local data controls.")}
    <section class="panel panel-inner">
      <form id="settings-profile">
        <h2 style="margin-top:0;font-family:Georgia,serif">Local profile</h2>
        <div class="field-grid">
          <div class="field">
            <label for="settings-name">Display name</label>
            <input id="settings-name" name="name" maxlength="80" value="${escapeHtml(state.profile.name)}">
          </div>
          <div class="field">
            <label for="settings-role">Role</label>
            <input id="settings-role" name="role" maxlength="80" value="${escapeHtml(state.profile.role)}">
          </div>
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Theme</legend>
          <div class="check-grid">
            <label><input type="radio" name="theme" value="forest" ${state.preferences.theme === "forest" ? "checked" : ""}> Forest Night</label>
            <label><input type="radio" name="theme" value="elderwood" ${state.preferences.theme === "elderwood" ? "checked" : ""}> Elderwood Light</label>
          </div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Work areas</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, state.profile.workAreas)}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend style="color:var(--muted);font-size:12px;margin-bottom:6px">Tools</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, state.profile.tools)}</div>
        </fieldset>
        <div class="form-actions"><button class="button primary" type="submit">Save settings</button></div>
      </form>
    </section>

    <section class="panel panel-inner" style="margin-top:12px">
      <h2 style="margin-top:0;font-family:Georgia,serif">Local data</h2>
      <p class="notice">No account or server is used. Export creates a JSON file on this device. Import replaces only validated Repository Guardian data.</p>
      <div class="entity-actions" style="margin-top:14px">
        <button class="button" id="export-data" type="button">Export JSON</button>
        <label class="button" for="import-data" style="display:inline-block">Import JSON</label>
        <input id="import-data" type="file" accept="application/json,.json" hidden>
        <button class="button danger" id="clear-data" type="button">Reset local data</button>
      </div>
      <p id="data-status" class="empty-copy" role="status"></p>
    </section>
  `;

  document.querySelector("#settings-profile").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    state.profile = validateProfile({
      name: form.get("name"),
      role: form.get("role"),
      workAreas: form.getAll("workAreas"),
      tools: form.getAll("tools"),
    });
    state.preferences.theme = form.get("theme") === "elderwood" ? "elderwood" : "forest";
    await storage.saveProfile(state.profile);
    await storage.savePreferences(state.preferences);
    setTheme(state.preferences.theme);
    document.querySelector("#profile-name").textContent = state.profile.name || "Local workspace";
  });

  document.querySelector("#export-data").addEventListener("click", () => {
    const payload = {
      format: "repository-guardian-local-export",
      version: 1,
      exportedAt: new Date().toISOString(),
      profile: state.profile,
      projects: state.projects,
      templates: state.templates,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "repository-guardian-local.json";
    link.click();
    URL.revokeObjectURL(url);
  });

  document.querySelector("#import-data").addEventListener("change", async (event) => {
    const status = document.querySelector("#data-status");
    const file = event.currentTarget.files?.[0];
    if (!file) return;
    if (file.size > 2_000_000) {
      status.textContent = "The import file is too large.";
      return;
    }
    try {
      const imported = parseExportPayload(await file.text());
      if (!globalThis.confirm("Replace local profile, projects, and templates with this validated import?")) return;
      state.profile = imported.profile ?? DEFAULT_PROFILE;
      state.projects = imported.projects;
      state.templates = imported.templates;
      await storage.saveProfile(state.profile);
      await storage.saveProjects(state.projects);
      await storage.saveTemplates(state.templates);
      document.querySelector("#profile-name").textContent = state.profile.name || "Local workspace";
      status.textContent = "Import complete.";
      renderSettings();
    } catch (error) {
      status.textContent = error.message;
    }
  });

  document.querySelector("#clear-data").addEventListener("click", async () => {
    if (!globalThis.confirm("Reset all Repository Guardian local extension data?")) return;
    await storage.clearWorkspace();
    state.profile = { ...DEFAULT_PROFILE };
    state.preferences = { ...DEFAULT_PREFERENCES };
    state.projects = [];
    state.templates = [];
    setTheme("forest");
    document.querySelector("#profile-name").textContent = "Local workspace";
    document.querySelectorAll(".nav-item").forEach((item) => item.disabled = false);
    renderOnboarding();
  });
}

initialize().catch((error) => {
  main.innerHTML = `
    <section class="panel panel-inner">
      <h1>Local storage unavailable</h1>
      <p class="empty-copy">${escapeHtml(error.message)}</p>
    </section>
  `;
});

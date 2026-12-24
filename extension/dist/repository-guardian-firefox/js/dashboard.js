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
import {
  choiceLabel,
  detectLanguage,
  normalizeLanguage,
  translate,
} from "./i18n.js";

const storage = createStorage();
const main = document.querySelector("#dashboard-main");
let state = null;
let activeView = "overview";
let selectedProjectId = null;
let language = detectLanguage();
const tr = (key, values) => translate(language, key, values);

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = String(value ?? "");
  return element.innerHTML;
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme === "elderwood" ? "elderwood" : "forest";
}

function updateStaticText() {
  document.documentElement.lang = language;
  document.title = `Repository Guardian | ${tr("archiveKicker")}`;
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    element.textContent = tr(element.dataset.i18n);
  });
  document.querySelector("#profile-name").textContent =
    state.profile.name || tr("storedLocally");
}

async function initialize() {
  state = await storage.load();
  state.profile = validateProfile(state.profile) ?? DEFAULT_PROFILE;
  state.preferences = { ...DEFAULT_PREFERENCES, ...(state.preferences ?? {}) };
  state.preferences.language = normalizeLanguage(
    state.preferences.language ?? detectLanguage(),
  );
  language = state.preferences.language;
  state.projects = state.projects.map(validateProject).filter(Boolean);
  state.templates = state.templates.map(validateTemplate).filter(Boolean);
  setTheme(state.preferences.theme);
  updateStaticText();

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
      <div><span class="eyebrow">${escapeHtml(tr("archiveKicker"))}</span><h1>${escapeHtml(title)}</h1><p>${escapeHtml(subtitle)}</p></div>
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
  const currentProject = state.projects.find((project) => project.status !== "archived") ?? state.projects[0] ?? null;
  const projectName = currentProject?.name ?? tr("noProject");
  const projectStatus = currentProject
    ? tr(`status_${currentProject.status}`)
    : tr("noProject");
  const projectUpdated = currentProject?.updatedAt?.slice(0, 10) ?? tr("unavailable");
  const statusClass = currentProject?.status === "active" ? "success" : currentProject ? "warning" : "empty";
  main.innerHTML = `
    <header class="topbar">
      <div class="page-heading">
        <span class="eyebrow">${tr("archiveKicker")}</span>
        <h1>${tr("guardianReady")}</h1>
        <p>${tr("welcomeSubtitle")}</p>
      </div>
      <div class="topbar-actions">
        <button class="icon-button" data-action="settings" type="button" aria-label="${tr("settings")}">
          <svg class="icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.93 4.93l2.12 2.12M16.95 16.95l2.12 2.12M2 12h3M19 12h3M4.93 19.07l2.12-2.12M16.95 7.05l2.12-2.12"/></svg>
        </button>
      </div>
    </header>

    <section class="guardian-hero">
      <div class="hero-copy">
        <h2>${tr("heroTitle")}</h2>
        <p>${tr("heroSubtitle")}</p>
        <div class="hero-actions">
          <button class="button primary" data-action="new-project" type="button">
            <svg class="icon small" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>
            ${tr("newScroll")}
          </button>
          <button class="button" data-action="projects" type="button">${tr("openProjects")}</button>
        </div>
      </div>
      <div class="hero-seal" aria-hidden="true">
        <svg class="icon" viewBox="0 0 24 24"><path d="M12 22V10"/><path d="M12 14c-4.6 0-8-3.4-8-8 4.6 0 8 3.4 8 8Z"/><path d="M12 10c0-4.2 3.4-7.4 8-8 0 4.6-3.4 8-8 8Z"/><path d="M5 22h14"/></svg>
      </div>
    </section>

    <section class="project-state" aria-label="${tr("statusLabel")}">
      <div class="project-main">
        <div class="project-glyph" aria-hidden="true">
          <svg class="icon" viewBox="0 0 24 24"><path d="M3.5 7.5h6l1.8 2h9.2v9.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2Z"/><path d="M3.5 7.5V5.5a2 2 0 0 1 2-2h4l1.8 2h5.2"/></svg>
        </div>
        <div class="project-copy">
          <h3>${escapeHtml(projectName)}</h3>
          <p>${currentProject ? escapeHtml(currentProject.description || tr("noDescription")) : tr("noProjectText")}</p>
          <span class="status-badge ${statusClass}">${escapeHtml(projectStatus)}</span>
        </div>
      </div>
      <div class="project-metric"><strong>${state.projects.length}</strong><span>${tr("projectsMetric")}</span></div>
      <div class="project-metric"><strong>${state.templates.length}</strong><span>${tr("templatesMetric")}</span></div>
      <div class="project-metric"><strong>${escapeHtml(projectUpdated)}</strong><span>${tr("updatedLabel")}</span></div>
    </section>

    <section aria-labelledby="workspace-title">
      <div class="section-row">
        <div><h2 id="workspace-title">${tr("workspaceTitle")}</h2><p>${tr("workspaceSubtitle")}</p></div>
      </div>
      <div class="stat-grid">
        ${statCard("projectsMetric", state.projects.length, "folder")}
        ${statCard("templatesMetric", state.templates.length, "scroll")}
        ${statCard("pathsMetric", state.profile.workAreas.length, "paths")}
        ${statCard("toolsMetric", state.profile.tools.length, "tools")}
      </div>
    </section>

    <section aria-label="${tr("quickStart")}">
      <div class="section-row">
        <div><h2>${tr("quickStart")}</h2><p>${tr("quickStartText")}</p></div>
      </div>
      <div class="quick-grid">
        ${quickCard("projects", "quickProjectTitle", "quickProjectText", "folder")}
        ${quickCard("templates", "quickTemplateTitle", "quickTemplateText", "scroll")}
        ${quickCard("settings", "quickSettingsTitle", "quickSettingsText", "settings")}
      </div>
    </section>
  `;
  bindGlobalActions();
  bindViewActions();
}

function renderOnboarding() {
  document.querySelectorAll(".nav-item").forEach((item) => item.disabled = true);
  main.innerHTML = `
    ${pageHeading(tr("localSetup"), tr("localSetupSubtitle"))}
    <form id="onboarding-form" class="panel panel-inner flourish-panel">
      <div class="field-grid">
        <div class="field full">
          <label for="onboarding-language">${tr("language")}</label>
          <select id="onboarding-language" name="language">
            <option value="en" ${language === "en" ? "selected" : ""}>English</option>
            <option value="ru" ${language === "ru" ? "selected" : ""}>Русский</option>
          </select>
        </div>
        <div class="field">
          <label for="profile-name-input">${tr("displayName")}</label>
          <input id="profile-name-input" name="name" maxlength="80" value="${escapeHtml(state.profile.name)}" autocomplete="name">
        </div>
        <div class="field">
          <label for="profile-role">${tr("role")}</label>
          <input id="profile-role" name="role" maxlength="80" value="${escapeHtml(state.profile.role)}" placeholder="${tr("rolePlaceholder")}">
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend class="field-legend">${tr("workAreas")}</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, state.profile.workAreas)}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend class="field-legend">${tr("tools")}</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, state.profile.tools)}</div>
        </fieldset>
      </div>
      <div class="form-actions">
        <button class="button primary" type="submit">${tr("saveProfile")}</button>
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
    language = normalizeLanguage(form.get("language"));
    state.preferences.language = language;
    state.preferences.onboardingComplete = true;
    await storage.saveProfile(state.profile);
    await storage.savePreferences(state.preferences);
    updateStaticText();
    document.querySelectorAll(".nav-item").forEach((item) => item.disabled = false);
    renderOverview();
  });
}

function checkboxes(name, choices, selected) {
  return choices.map((choice) => `
    <label>
      <input type="checkbox" name="${escapeHtml(name)}" value="${escapeHtml(choice)}"
        ${selected.includes(choice) ? "checked" : ""}>
      <span>${escapeHtml(choiceLabel(language, choice))}</span>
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

function bindViewActions() {
  document.querySelectorAll("[data-action='projects'], [data-action='templates'], [data-action='settings']").forEach((button) => {
    button.addEventListener("click", () => {
      activeView = button.dataset.action;
      document.querySelectorAll(".nav-item").forEach((item) => {
        item.classList.toggle("active", item.dataset.view === activeView);
      });
      render(activeView);
    });
  });
}

function statIcon(type) {
  if (type === "folder") {
    return `<svg class="icon" viewBox="0 0 24 24"><path d="M3.5 7.5h6l1.8 2h9.2v9.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2Z"/><path d="M3.5 7.5V5.5a2 2 0 0 1 2-2h4l1.8 2h5.2"/></svg>`;
  }
  if (type === "scroll") {
    return `<svg class="icon" viewBox="0 0 24 24"><path d="M6 3h9l3 3v15H6Z"/><path d="M15 3v4h4M9 11h6M9 15h6"/></svg>`;
  }
  if (type === "paths") {
    return `<svg class="icon" viewBox="0 0 24 24"><circle cx="5" cy="5" r="2"/><circle cx="19" cy="19" r="2"/><path d="M7 5h4a4 4 0 0 1 4 4v6a4 4 0 0 0 4 4"/></svg>`;
  }
  return `<svg class="icon" viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 1 1-5-5l3.5 3.5a4 4 0 0 1 1.5 1.5Z"/><path d="m9.2 11.8-6 6a2.1 2.1 0 0 0 3 3l6-6"/><path d="m14 10 7-7"/></svg>`;
}

function statCard(labelKey, value, iconType) {
  return `
    <article class="stat-card">
      <div class="stat-card-head"><span>${tr(labelKey)}</span>${statIcon(iconType)}</div>
      <strong>${escapeHtml(String(value))}</strong>
      <span>${tr("protectedLocal")}</span>
    </article>
  `;
}

function quickCard(action, titleKey, textKey, iconType) {
  return `
    <button class="quick-card" data-action="${action}" type="button">
      <div class="quick-card-head">${statIcon(iconType)}<svg class="icon small" viewBox="0 0 24 24"><path d="m9 18 6-6-6-6"/></svg></div>
      <h3>${tr(titleKey)}</h3>
      <p>${tr(textKey)}</p>
    </button>
  `;
}

function renderProjects() {
  main.innerHTML = `
    ${pageHeading(
      tr("projectsTitle"),
      tr("projectsSubtitle"),
      `<button class="button gold" data-action="new-project" type="button">${tr("newProject")}</button>`,
    )}
    ${selectedProjectId ? renderProjectDetail(selectedProjectId) : `
      ${state.projects.length
        ? `<div class="card-grid">${state.projects.map(projectCard).join("")}</div>`
        : `<div class="panel panel-inner flourish-panel"><p class="empty-copy">${tr("noProjects")}</p><button class="button primary" data-action="new-project" type="button">${tr("createFirstProject")}</button></div>`}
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
      <p>${escapeHtml(project.description || tr("noDescription"))}</p>
      <div class="tag-row">
        <span class="tag">${escapeHtml(project.engine || tr("general"))}</span>
        <span class="tag">${escapeHtml(tr(`status_${project.status}`))}</span>
      </div>
      <div class="entity-actions">
        <button class="button" type="button" data-project-id="${escapeHtml(project.id)}">${tr("viewDetails")}</button>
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
      <button class="button" data-project-back type="button">${tr("backToProjects")}</button>
      <div class="detail-grid" style="margin-top:16px">
        <div>
          <h2 style="margin-top:0;font-family:Georgia,serif">${escapeHtml(project.name)}</h2>
          <p class="empty-copy">${escapeHtml(project.description || tr("noDescription"))}</p>
        </div>
        <dl>
          <dt>${tr("status")}</dt><dd>${escapeHtml(tr(`status_${project.status}`))}</dd>
          <dt>${tr("engine")}</dt><dd>${escapeHtml(project.engine || tr("general"))}</dd>
          <dt>${tr("updated")}</dt><dd>${escapeHtml(project.updatedAt.slice(0, 10))}</dd>
        </dl>
      </div>
      <div class="tag-row">
        ${project.workAreas.map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
        ${project.tools.map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
      </div>
      <div class="form-actions">
        <button class="button" data-project-archive="${escapeHtml(project.id)}" type="button">
          ${project.status === "archived" ? tr("restore") : tr("archive")}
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
    ${pageHeading(tr("createProjectTitle"), tr("createProjectSubtitle"))}
    <form id="project-form" class="panel panel-inner flourish-panel">
      <div class="field-grid">
        <div class="field full">
          <label for="project-name">${tr("projectName")}</label>
          <input id="project-name" name="name" maxlength="100" required placeholder="${tr("projectNamePlaceholder")}">
        </div>
        <div class="field full">
          <label for="project-description">${tr("description")}</label>
          <textarea id="project-description" name="description" maxlength="500">${escapeHtml(template?.description ?? "")}</textarea>
        </div>
        <div class="field">
          <label for="project-engine">${tr("engine")}</label>
          <input id="project-engine" name="engine" maxlength="80" value="${escapeHtml(template?.engine ?? "")}" placeholder="${tr("enginePlaceholder")}">
        </div>
        <div class="field">
          <label for="project-template">${tr("baseTemplate")}</label>
          <select id="project-template" name="templateId">
            <option value="">${tr("none")}</option>
            ${state.templates.map((item) => `<option value="${escapeHtml(item.id)}" ${item.id === templateId ? "selected" : ""}>${escapeHtml(item.name)}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="form-actions">
        <button class="button" data-action="cancel-project" type="button">${tr("cancel")}</button>
        <button class="button primary" type="submit">${tr("createProjectSubmit")}</button>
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
      tr("templatesTitle"),
      tr("templatesSubtitle"),
      `<button class="button gold" data-action="new-template" type="button">${tr("newTemplate")}</button>`,
    )}
    ${state.templates.length
      ? `<div class="card-grid">${state.templates.map(templateCard).join("")}</div>`
      : `<div class="panel panel-inner flourish-panel"><p class="empty-copy">${tr("noTemplates")}</p><button class="button primary" data-action="new-template" type="button">${tr("createFirstTemplate")}</button></div>`}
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
      <p>${escapeHtml(template.description || tr("noDescription"))}</p>
      <div class="tag-row">
        <span class="tag">${escapeHtml(template.engine || tr("general"))}</span>
        ${template.workAreas.slice(0, 3).map((value) => `<span class="tag">${escapeHtml(value)}</span>`).join("")}
      </div>
      <div class="entity-actions">
        <button class="button primary" type="button" data-use-template="${escapeHtml(template.id)}">${tr("useTemplate")}</button>
        <button class="button" type="button" data-delete-template="${escapeHtml(template.id)}">${tr("delete")}</button>
      </div>
    </article>
  `;
}

function renderTemplateForm() {
  main.innerHTML = `
    ${pageHeading(tr("createTemplateTitle"), tr("createTemplateSubtitle"))}
    <form id="template-form" class="panel panel-inner flourish-panel">
      <div class="field-grid">
        <div class="field full">
          <label for="template-name">${tr("templateName")}</label>
          <input id="template-name" name="name" maxlength="100" required placeholder="${tr("templateNamePlaceholder")}">
        </div>
        <div class="field full">
          <label for="template-description">${tr("description")}</label>
          <textarea id="template-description" name="description" maxlength="500"></textarea>
        </div>
        <div class="field full">
          <label for="template-engine">${tr("engine")}</label>
          <input id="template-engine" name="engine" maxlength="80" placeholder="${tr("enginePlaceholder")}">
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend class="field-legend">${tr("workAreas")}</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, [])}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:0">
          <legend class="field-legend">${tr("tools")}</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, [])}</div>
        </fieldset>
      </div>
      <div class="form-actions">
        <button class="button" data-action="cancel-template" type="button">${tr("cancel")}</button>
        <button class="button primary" type="submit">${tr("templateSubmit")}</button>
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
    ${pageHeading(tr("settingsTitle"), tr("settingsSubtitle"))}
    <section class="panel panel-inner flourish-panel">
      <form id="settings-profile">
        <h2 class="section-title">${tr("localProfile")}</h2>
        <div class="field" style="margin-bottom:14px">
          <label for="settings-language">${tr("language")}</label>
          <select id="settings-language" name="language">
            <option value="en" ${language === "en" ? "selected" : ""}>English</option>
            <option value="ru" ${language === "ru" ? "selected" : ""}>Русский</option>
          </select>
        </div>
        <div class="field-grid">
          <div class="field">
            <label for="settings-name">${tr("displayName")}</label>
            <input id="settings-name" name="name" maxlength="80" value="${escapeHtml(state.profile.name)}">
          </div>
          <div class="field">
            <label for="settings-role">${tr("role")}</label>
            <input id="settings-role" name="role" maxlength="80" value="${escapeHtml(state.profile.role)}">
          </div>
        </div>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend class="field-legend">${tr("appearance")}</legend>
          <div class="check-grid">
            <label><input type="radio" name="theme" value="forest" ${state.preferences.theme === "forest" ? "checked" : ""}> ${tr("forestNight")}</label>
            <label><input type="radio" name="theme" value="elderwood" ${state.preferences.theme === "elderwood" ? "checked" : ""}> ${tr("elderwoodLight")}</label>
          </div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend class="field-legend">${tr("workAreas")}</legend>
          <div class="check-grid">${checkboxes("workAreas", WORK_AREAS, state.profile.workAreas)}</div>
        </fieldset>
        <fieldset class="field full" style="border:0;padding:0;margin:14px 0 0">
          <legend class="field-legend">${tr("tools")}</legend>
          <div class="check-grid">${checkboxes("tools", TOOLS, state.profile.tools)}</div>
        </fieldset>
        <div class="form-actions"><button class="button primary" type="submit">${tr("saveSettings")}</button></div>
      </form>
    </section>

    <section class="panel panel-inner" style="margin-top:12px">
      <h2 class="section-title">${tr("localData")}</h2>
      <p class="notice">${tr("privacyNote")}</p>
      <div class="entity-actions" style="margin-top:14px">
        <button class="button" id="export-data" type="button">${tr("export")}</button>
        <label class="button" for="import-data" style="display:inline-block">${tr("import")}</label>
        <input id="import-data" type="file" accept="application/json,.json" hidden>
        <button class="button danger" id="clear-data" type="button">${tr("reset")}</button>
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
    language = normalizeLanguage(form.get("language"));
    state.preferences.language = language;
    await storage.saveProfile(state.profile);
    await storage.savePreferences(state.preferences);
    setTheme(state.preferences.theme);
    updateStaticText();
    renderSettings();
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
      status.textContent = tr("tooLarge");
      return;
    }
    try {
      const imported = parseExportPayload(await file.text());
      if (!globalThis.confirm(tr("confirmImport"))) return;
      state.profile = imported.profile ?? DEFAULT_PROFILE;
      state.projects = imported.projects;
      state.templates = imported.templates;
      await storage.saveProfile(state.profile);
      await storage.saveProjects(state.projects);
      await storage.saveTemplates(state.templates);
      updateStaticText();
      status.textContent = tr("importComplete");
      renderSettings();
    } catch (error) {
      status.textContent = error.message;
    }
  });

  document.querySelector("#clear-data").addEventListener("click", async () => {
    if (!globalThis.confirm(tr("confirmReset"))) return;
    await storage.clearWorkspace();
    state.profile = { ...DEFAULT_PROFILE };
    state.preferences = { ...DEFAULT_PREFERENCES };
    state.projects = [];
    state.templates = [];
    setTheme("forest");
    language = detectLanguage();
    state.preferences.language = language;
    updateStaticText();
    document.querySelectorAll(".nav-item").forEach((item) => item.disabled = false);
    renderOnboarding();
  });
}

initialize().catch((error) => {
  state = state ?? {
    profile: { ...DEFAULT_PROFILE },
    preferences: { ...DEFAULT_PREFERENCES, language },
    projects: [],
    templates: [],
  };
  setTheme(state.preferences.theme);
  updateStaticText();
  main.innerHTML = `
    <header class="topbar">
      <div class="page-heading">
        <span class="eyebrow">${escapeHtml(tr("archiveKicker"))}</span>
        <h1>${escapeHtml(tr("welcomeTitle"))}</h1>
        <p>${escapeHtml(tr("storageUnavailable"))}</p>
      </div>
    </header>
    <section class="panel panel-inner">
      <h2 class="section-title">${escapeHtml(tr("storageUnavailable"))}</h2>
      <p class="empty-copy">${escapeHtml(error.message)}</p>
    </section>
  `;
});

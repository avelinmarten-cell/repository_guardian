import { createStorage } from "./storage.js";
import { cleanText } from "./models.js";
import { detectLanguage, normalizeLanguage, translate } from "./i18n.js";

const content = document.querySelector("#popup-content");
const openDashboard = document.querySelector("#open-dashboard");

openDashboard.addEventListener("click", () => {
  if (globalThis.browser?.runtime?.openOptionsPage) {
    browser.runtime.openOptionsPage();
  } else if (globalThis.chrome?.runtime?.openOptionsPage) {
    chrome.runtime.openOptionsPage();
  } else {
    globalThis.location.href = "dashboard.html";
  }
});

async function render() {
  try {
    const storage = createStorage();
    const state = await storage.load();
    const language = normalizeLanguage(state.preferences.language ?? detectLanguage());
    const tr = (key, values) => translate(language, key, values);
    document.documentElement.lang = language;
    document.documentElement.dataset.theme =
      state.preferences.theme === "elderwood" ? "elderwood" : "forest";
    document.querySelectorAll("[data-i18n]").forEach((element) => {
      element.textContent = tr(element.dataset.i18n);
    });

    if (!state.preferences.onboardingComplete) {
      content.innerHTML = `
        <p class="empty-copy">${escapeHtml(tr("setupPrompt"))}</p>
      `;
      openDashboard.textContent = tr("startSetup");
      return;
    }

    const name = cleanText(state.profile.name, 80) || tr("localGuardian");
    content.innerHTML = `
      <div class="summary-grid">
        <div class="summary-card"><strong>${state.projects.length}</strong><span>${escapeHtml(tr("projectCount"))}</span></div>
        <div class="summary-card"><strong>${state.templates.length}</strong><span>${escapeHtml(tr("templateCount"))}</span></div>
      </div>
      <p class="empty-copy">${escapeHtml(tr("welcomeUser", { name }))}</p>
    `;
    openDashboard.textContent = tr("openDashboard");
  } catch (error) {
    content.innerHTML = `<p class="empty-copy">${escapeHtml(error.message)}</p>`;
  }
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = String(value);
  return element.innerHTML;
}

render();

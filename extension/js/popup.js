import { createStorage } from "./storage.js";
import { cleanText } from "./models.js";

const content = document.querySelector("#popup-content");
const openDashboard = document.querySelector("#open-dashboard");

openDashboard.addEventListener("click", () => {
  if (globalThis.chrome?.runtime?.openOptionsPage) {
    chrome.runtime.openOptionsPage();
  } else {
    globalThis.location.href = "dashboard.html";
  }
});

async function render() {
  try {
    const storage = createStorage();
    const state = await storage.load();
    document.documentElement.dataset.theme =
      state.preferences.theme === "elderwood" ? "elderwood" : "forest";

    if (!state.preferences.onboardingComplete) {
      content.innerHTML = `
        <p class="empty-copy">Set up your local workspace and choose where you work.</p>
      `;
      openDashboard.textContent = "Start local setup";
      return;
    }

    const name = cleanText(state.profile.name, 80) || "Local guardian";
    content.innerHTML = `
      <div class="summary-grid">
        <div class="summary-card"><strong>${state.projects.length}</strong><span>Projects</span></div>
        <div class="summary-card"><strong>${state.templates.length}</strong><span>Templates</span></div>
      </div>
      <p class="empty-copy">Welcome, ${escapeHtml(name)}.</p>
    `;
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

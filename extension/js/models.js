export const WORK_AREAS = [
  "Game",
  "Assets",
  "Backend",
  "Frontend",
  "Mobile",
  "Web",
  "Data",
];

export const TOOLS = [
  "Unity",
  "Unreal Engine",
  "Blender",
  "Photoshop",
  "Git",
  "FastAPI",
  "React",
  "Python",
];

export function createId(prefix = "item") {
  const random = globalThis.crypto?.randomUUID?.() ??
    `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  return `${prefix}-${random}`;
}

export function cleanText(value, maxLength) {
  if (typeof value !== "string") return "";
  return value.trim().replace(/\s+/g, " ").slice(0, maxLength);
}

export function validateProfile(profile) {
  if (!profile || typeof profile !== "object") return null;
  return {
    name: cleanText(profile.name, 80),
    role: cleanText(profile.role, 80),
    workAreas: Array.isArray(profile.workAreas)
      ? [...new Set(profile.workAreas.filter((value) => WORK_AREAS.includes(value)))]
      : [],
    tools: Array.isArray(profile.tools)
      ? [...new Set(profile.tools.filter((value) => TOOLS.includes(value)))]
      : [],
  };
}

export function validateProject(project) {
  if (!project || typeof project !== "object") return null;
  const name = cleanText(project.name, 100);
  if (!name) return null;
  return {
    id: cleanText(project.id, 150) || createId("project"),
    name,
    description: cleanText(project.description, 500),
    engine: cleanText(project.engine, 80),
    workAreas: Array.isArray(project.workAreas)
      ? project.workAreas.filter((value) => typeof value === "string").slice(0, 20)
      : [],
    tools: Array.isArray(project.tools)
      ? project.tools.filter((value) => typeof value === "string").slice(0, 30)
      : [],
    templateId: cleanText(project.templateId, 150) || null,
    status: ["active", "paused", "archived"].includes(project.status)
      ? project.status
      : "active",
    createdAt: cleanText(project.createdAt, 50) || new Date().toISOString(),
    updatedAt: cleanText(project.updatedAt, 50) || new Date().toISOString(),
  };
}

export function validateTemplate(template) {
  if (!template || typeof template !== "object") return null;
  const name = cleanText(template.name, 100);
  if (!name) return null;
  return {
    id: cleanText(template.id, 150) || createId("template"),
    name,
    description: cleanText(template.description, 500),
    engine: cleanText(template.engine, 80),
    workAreas: Array.isArray(template.workAreas)
      ? template.workAreas.filter((value) => typeof value === "string").slice(0, 20)
      : [],
    tools: Array.isArray(template.tools)
      ? template.tools.filter((value) => typeof value === "string").slice(0, 30)
      : [],
    createdAt: cleanText(template.createdAt, 50) || new Date().toISOString(),
    updatedAt: cleanText(template.updatedAt, 50) || new Date().toISOString(),
  };
}

export function parseExportPayload(text) {
  if (typeof text !== "string" || text.length > 2_000_000) {
    throw new Error("The import file is missing or too large.");
  }
  let payload;
  try {
    payload = JSON.parse(text);
  } catch {
    throw new Error("The import file is not valid JSON.");
  }
  if (!payload || payload.format !== "repository-guardian-local-export") {
    throw new Error("This is not a Repository Guardian local export.");
  }
  if (payload.version !== 1) {
    throw new Error("This export format version is not supported.");
  }
  const projects = Array.isArray(payload.projects)
    ? payload.projects.map(validateProject).filter(Boolean).slice(0, 500)
    : [];
  const templates = Array.isArray(payload.templates)
    ? payload.templates.map(validateTemplate).filter(Boolean).slice(0, 200)
    : [];
  const profile = validateProfile(payload.profile);
  return { profile, projects, templates };
}

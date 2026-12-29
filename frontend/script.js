// MailGenAI frontend logic: plain JavaScript, no framework.
"use strict";

// Empty string = "same server that served this page" (http://localhost:8000).
// If you host the frontend somewhere else, put the backend URL here, e.g.
// "https://mailgenai-api.onrender.com", and add the frontend's address to ALLOWED_ORIGINS.
const API_BASE_URL = "";
const HISTORY_PAGE_SIZE = 10;

const TYPE_LABELS = {
  cold_email: "Cold email",
  follow_up: "Follow-up",
  linkedin_message: "LinkedIn note",
  networking_message: "Networking",
};

// ---------- small helpers ----------
const $ = (id) => document.getElementById(id);

const state = {
  token: sessionStorage.getItem("mailgenai_token"),
  user: JSON.parse(sessionStorage.getItem("mailgenai_user") || "null"),
  authMode: "login",
  historySkip: 0,
};

function newRequestId() {
  // A unique id per click so the backend can ignore accidental double submissions.
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function formatError(data, status) {
  // FastAPI sends {"detail": "text"} or, for 422, {"detail": [{loc: [...], msg: "..."}]}.
  if (data && Array.isArray(data.detail)) {
    return data.detail.map((e) => `${e.loc[e.loc.length - 1]}: ${e.msg}`).join("\n");
  }
  if (data && typeof data.detail === "string") return data.detail;
  return `Request failed (HTTP ${status}).`;
}

// One function for every call to our REST API.
async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (networkError) {
    throw new Error("Cannot reach the MailGenAI server. Is it running?");
  }

  if (response.status === 204) return null; // No Content (successful DELETE)
  const data = await response.json().catch(() => null);

  if (response.status === 401 && state.token) {
    logout();
    throw new Error("Your session expired. Please log in again.");
  }
  if (!response.ok) throw new Error(formatError(data, response.status));
  return data;
}

// ---------- authentication ----------
function setAuthMode(mode) {
  state.authMode = mode;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === mode));
  $("name-field").classList.toggle("hidden", mode !== "register");
  $("auth-submit").textContent = mode === "register" ? "Create account" : "Log in";
  $("auth-message").textContent = "";
}

async function handleAuth(event) {
  event.preventDefault();
  const email = $("auth-email").value.trim();
  const password = $("auth-password").value;
  const message = $("auth-message");
  message.className = "message";
  message.textContent = "";
  $("auth-submit").disabled = true;
  try {
    if (state.authMode === "register") {
      await api("/auth/register", { method: "POST", body: { name: $("auth-name").value.trim(), email, password } });
    }
    const login = await api("/auth/login", { method: "POST", body: { email, password } });
    state.token = login.access_token;
    state.user = login.user;
    sessionStorage.setItem("mailgenai_token", state.token);
    sessionStorage.setItem("mailgenai_user", JSON.stringify(state.user));
    $("auth-password").value = "";
    showApp();
  } catch (error) {
    message.textContent = error.message;
  } finally {
    $("auth-submit").disabled = false;
  }
}

function logout() {
  state.token = null;
  state.user = null;
  sessionStorage.removeItem("mailgenai_token");
  sessionStorage.removeItem("mailgenai_user");
  $("app-section").classList.add("hidden");
  $("user-bar").classList.add("hidden");
  $("auth-section").classList.remove("hidden");
}

function showApp() {
  $("auth-section").classList.add("hidden");
  $("app-section").classList.remove("hidden");
  $("user-bar").classList.remove("hidden");
  $("user-name").textContent = `Signed in as ${state.user.name}`;
  if (!$("sender_name").value) $("sender_name").value = state.user.name;
  updateModeFields();
  loadHistory(true);
}

// ---------- generation ----------
const COMMON_FIELDS = [
  "recipient_name", "recipient_role", "recipient_company", "sender_name",
  "sender_background", "relevant_experience", "purpose", "additional_context",
];
const MODE_FIELDS = {
  "cold-email": [],
  "follow-up": ["previous_message_summary", "days_since_last_contact", "new_information"],
  "linkedin-message": [],
  "networking-message": ["connection_context"],
};

function updateModeFields() {
  const mode = $("outreach-type").value;
  document.querySelectorAll(".mode-fields").forEach((box) => {
    box.classList.toggle("visible", box.dataset.mode === mode);
  });
}

function collectPayload(mode) {
  const payload = { tone: $("tone").value, client_request_id: newRequestId() };
  for (const field of [...COMMON_FIELDS, ...MODE_FIELDS[mode]]) {
    const value = $(field).value.trim();
    if (value === "") continue; // leave out empty optional fields
    payload[field] = field === "days_since_last_contact" ? Number(value) : value;
  }
  return payload;
}

function validate(mode, payload) {
  const problems = [];
  if (!payload.recipient_name) problems.push("Recipient name is required.");
  if (!payload.sender_name) problems.push("Your name is required.");
  if (!payload.purpose || payload.purpose.length < 5) problems.push("Purpose needs at least 5 characters.");
  if (mode === "follow-up" && (!payload.previous_message_summary || payload.previous_message_summary.length < 5)) {
    problems.push("Describe your previous message (at least 5 characters).");
  }
  return problems;
}

async function handleGenerate(event) {
  event.preventDefault();
  const mode = $("outreach-type").value;
  const payload = collectPayload(mode);
  const message = $("generate-message");
  const button = $("generate-btn");

  const problems = validate(mode, payload);
  if (problems.length) {
    message.textContent = problems.join("\n");
    return;
  }

  message.textContent = "";
  button.disabled = true;
  button.textContent = "Generating...";
  try {
    const result = await api(`/generate/${mode}`, { method: "POST", body: payload });
    showOutput(result);
    loadHistory(true);
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Generate";
  }
}

function showOutput(result) {
  $("output-empty").classList.add("hidden");
  $("output").classList.remove("hidden");

  const subject = $("output-subject");
  subject.classList.toggle("hidden", !result.subject);
  subject.textContent = result.subject ? `Subject: ${result.subject}` : "";

  const text = result.edited_content || result.content;
  $("output-content").textContent = text; // textContent, never innerHTML: no HTML injection
  $("output-meta").textContent =
    `${TYPE_LABELS[result.outreach_type]} | ${result.model} | ${result.usage.total_tokens} tokens` +
    (result.saved === false ? " | NOT saved" : "");
  $("char-count").textContent = `${text.length} characters`;

  const list = $("output-warnings");
  list.replaceChildren();
  for (const warning of result.warnings || []) {
    const li = document.createElement("li");
    li.textContent = warning;
    list.appendChild(li);
  }
}

async function copyOutput() {
  const subject = $("output-subject").textContent;
  const body = $("output-content").textContent;
  const text = subject ? `${subject}\n\n${body}` : body;
  try {
    await navigator.clipboard.writeText(text);
    $("copy-btn").textContent = "Copied!";
  } catch {
    $("copy-btn").textContent = "Copy failed - select the text manually";
  }
  setTimeout(() => ($("copy-btn").textContent = "Copy to clipboard"), 1500);
}

// ---------- history ----------
async function loadHistory(reset = false) {
  if (!state.user) return;
  if (reset) {
    state.historySkip = 0;
    $("history-list").replaceChildren();
  }
  const params = new URLSearchParams({ limit: HISTORY_PAGE_SIZE, skip: state.historySkip });
  const filter = $("history-filter").value;
  if (filter) params.set("outreach_type", filter);

  try {
    const page = await api(`/history/${state.user.user_id}?${params}`);
    page.items.forEach((item) => $("history-list").appendChild(renderHistoryItem(item)));
    state.historySkip += page.items.length;
    $("history-empty").classList.toggle("hidden", page.total > 0);
    $("load-more-btn").classList.toggle("hidden", !page.has_more);
  } catch (error) {
    $("generate-message").textContent = `Could not load history: ${error.message}`;
  }
}

function renderHistoryItem(item) {
  const li = document.createElement("li");
  li.className = "history-item";

  const header = document.createElement("header");
  const title = document.createElement("strong");
  const company = item.recipient_company ? ` (${item.recipient_company})` : "";
  title.textContent = `${item.recipient_name}${company}`;
  const badge = document.createElement("span");
  badge.className = "badge";
  badge.textContent = TYPE_LABELS[item.outreach_type];
  const date = document.createElement("span");
  date.className = "meta";
  date.textContent = new Date(item.created_at).toLocaleString();
  header.append(title, badge, date);

  const preview = document.createElement("p");
  preview.className = "preview";
  const text = item.subject || item.content;
  preview.textContent = text.length > 140 ? `${text.slice(0, 140)}...` : text;

  const actions = document.createElement("div");
  actions.className = "item-actions";
  actions.append(
    makeButton("View", () => showOutput({ ...item, saved: true })),
    makeButton(item.is_favorite ? "Unstar" : "Star", () => toggleFavorite(item)),
    makeButton("Delete", () => deleteItem(item, li), "btn-danger"),
  );

  li.append(header, preview, actions);
  return li;
}

function makeButton(label, onClick, extraClass = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `btn btn-small ${extraClass}`.trim();
  button.textContent = label;
  button.addEventListener("click", onClick);
  return button;
}

async function toggleFavorite(item) {
  try {
    await api(`/history/${state.user.user_id}/${item.record_id}`, {
      method: "PATCH",
      body: { is_favorite: !item.is_favorite },
    });
    loadHistory(true);
  } catch (error) {
    alert(error.message);
  }
}

async function deleteItem(item, element) {
  if (!confirm("Delete this message from your history? This cannot be undone.")) return;
  try {
    await api(`/history/${state.user.user_id}/${item.record_id}`, { method: "DELETE" });
    element.remove();
    state.historySkip = Math.max(0, state.historySkip - 1);
  } catch (error) {
    alert(error.message);
  }
}

// ---------- wire up events once the page has loaded ----------
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => setAuthMode(tab.dataset.tab)));
  $("auth-form").addEventListener("submit", handleAuth);
  $("logout-btn").addEventListener("click", logout);
  $("outreach-type").addEventListener("change", updateModeFields);
  $("generate-form").addEventListener("submit", handleGenerate);
  $("copy-btn").addEventListener("click", copyOutput);
  $("history-filter").addEventListener("change", () => loadHistory(true));
  $("load-more-btn").addEventListener("click", () => loadHistory(false));

  if (state.token && state.user) showApp();
});

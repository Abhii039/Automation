const STORAGE_KEY = "hr_outreach_gh_cfg";
const WORKFLOW_PATH = ".github/workflows/hr_mailer.yml";
const CONTACTS_PATH = "hr_contacts.csv";
const RESUME_PATH = "resume.pdf";
const SUBJECT_PATH = "templates/hr_subject.txt";
const TEXT_PATH = "templates/hr_email.txt";
const HTML_PATH = "templates/hr_email.html";

const state = {
  repo: "Abhii039/Automation",
  branch: "main",
  token: "",
  contacts: [],
  contactsSha: null,
  contactsDirty: false,
  shas: {},
  workflowRaw: "",
  pollTimer: null,
};

const $ = (id) => document.getElementById(id);

function showToast(msg, isError = false) {
  const el = $("toast");
  el.textContent = msg;
  el.style.borderColor = isError ? "var(--danger)" : "var(--secondary)";
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 4000);
}

// --- Base64 UTF-8 helpers ---
function utf8ToBase64(str) {
  const bytes = new TextEncoder().encode(str);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin);
}

function base64ToUtf8(b64) {
  const bin = atob(b64.replace(/\s/g, ""));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

// --- GitHub API wrapper ---
async function ghFetch(endpoint, options = {}) {
  const url = `https://api.github.com/repos/${state.repo}${endpoint}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      Authorization: `Bearer ${state.token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.message || `GitHub API error (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

async function getFile(path) {
  const data = await ghFetch(`/contents/${path}?ref=${encodeURIComponent(state.branch)}`);
  state.shas[path] = data.sha;
  return {
    sha: data.sha,
    size: data.size,
    htmlUrl: data.html_url,
    content: data.content ? base64ToUtf8(data.content) : "",
  };
}

async function putFile(path, base64Content, message) {
  const body = {
    message,
    content: base64Content,
    branch: state.branch,
  };
  if (state.shas[path]) body.sha = state.shas[path];
  const res = await ghFetch(`/contents/${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  state.shas[path] = res.content.sha;
  return res;
}

// --- CSV parser / serializer ---
function parseCsv(text) {
  const rows = [];
  let cur = "", inQuotes = false, row = [];
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"' && text[i + 1] === '"') { cur += '"'; i++; }
      else if (ch === '"') { inQuotes = false; }
      else { cur += ch; }
    } else {
      if (ch === '"') { inQuotes = true; }
      else if (ch === ",") { row.push(cur); cur = ""; }
      else if (ch === "\n" || ch === "\r") {
        if (ch === "\r" && text[i + 1] === "\n") i++;
        row.push(cur); cur = "";
        if (row.some((c) => c.trim() !== "")) rows.push(row);
        row = [];
      } else { cur += ch; }
    }
  }
  if (cur.length > 0 || row.length > 0) {
    row.push(cur);
    if (row.some((c) => c.trim() !== "")) rows.push(row);
  }
  if (rows.length === 0) return [];
  const headers = rows[0].map((h) => h.trim());
  return rows.slice(1).map((r) => {
    const obj = {};
    headers.forEach((h, idx) => (obj[h] = (r[idx] || "").trim()));
    return obj;
  }).filter((c) => c.email);
}

function serializeCsv(contacts) {
  const baseHeaders = ["email", "name", "company", "status", "sent_at"];
  const headers = [...baseHeaders];
  contacts.forEach((c) => {
    Object.keys(c).forEach((k) => {
      if (!headers.includes(k)) headers.push(k);
    });
  });
  const esc = (v) => {
    const s = String(v ?? "");
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [headers.join(",")];
  contacts.forEach((c) => {
    lines.push(headers.map((h) => esc(c[h] || "")).join(","));
  });
  return lines.join("\n") + "\n";
}

// --- Contacts UI ---
function setContactsDirty(dirty) {
  state.contactsDirty = dirty;
  $("contactsDirtyBadge").classList.toggle("hidden", !dirty);
}

function renderStats() {
  const total = state.contacts.length;
  const pending = state.contacts.filter((c) => ["", "pending"].includes((c.status || "").toLowerCase())).length;
  const sent = state.contacts.filter((c) => (c.status || "").toLowerCase() === "sent").length;
  const skipped = state.contacts.filter((c) => (c.status || "").toLowerCase() === "skipped").length;
  $("contactStats").innerHTML = `
    <span class="badge badge-muted">Total: ${total}</span>
    <span class="badge badge-info">Pending: ${pending}</span>
    <span class="badge badge-ok">Sent: ${sent}</span>
    <span class="badge badge-warn">Skipped: ${skipped}</span>
  `;
}

function statusBadge(status) {
  const s = (status || "pending").toLowerCase();
  if (s === "sent") return `<span class="badge badge-ok">sent</span>`;
  if (s === "skipped") return `<span class="badge badge-warn">skipped</span>`;
  if (s.startsWith("error")) return `<span class="badge badge-err">${escapeHtml(status)}</span>`;
  return `<span class="badge badge-info">pending</span>`;
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderContacts() {
  renderStats();
  const q = $("searchContacts").value.trim().toLowerCase();
  const filter = $("statusFilter").value;
  const tbody = $("contactsTableBody");
  tbody.innerHTML = "";

  state.contacts.forEach((c, idx) => {
    const st = (c.status || "pending").toLowerCase();
    if (filter === "pending" && !["", "pending"].includes(st)) return;
    if (filter === "sent" && st !== "sent") return;
    if (filter === "skipped" && st !== "skipped") return;
    if (filter === "error" && !st.startsWith("error")) return;

    const hay = `${c.email} ${c.name} ${c.company}`.toLowerCase();
    if (q && !hay.includes(q)) return;

    const isSkipped = st === "skipped";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${escapeHtml(c.email)}</td>
      <td>${escapeHtml(c.name || "")}</td>
      <td>${escapeHtml(c.company || "")}</td>
      <td>${statusBadge(c.status)}</td>
      <td>${escapeHtml(c.sent_at || "-")}</td>
      <td>
        <div class="actions-row">
          <button class="btn btn-sm btn-ghost" data-action="toggle" data-idx="${idx}">
            ${isSkipped ? "Enable" : "Skip"}
          </button>
          <button class="btn btn-sm btn-primary" data-action="send" data-idx="${idx}">Send</button>
          <button class="btn btn-sm btn-danger" data-action="remove" data-idx="${idx}">Remove</button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

// --- Schedule IST <-> UTC helpers ---
function utcCronToIstTime(cronExpr) {
  const parts = cronExpr.trim().split(/\s+/);
  if (parts.length < 2) return "09:30";
  const utcMin = parseInt(parts[0], 10);
  const utcHour = parseInt(parts[1], 10);
  if (Number.isNaN(utcMin) || Number.isNaN(utcHour)) return "09:30";
  let totalMin = utcHour * 60 + utcMin + 330; // +5h30m
  totalMin = ((totalMin % 1440) + 1440) % 1440;
  const hh = String(Math.floor(totalMin / 60)).padStart(2, "0");
  const mm = String(totalMin % 60).padStart(2, "0");
  return `${hh}:${mm}`;
}

function istTimeToUtcCron(istTime) {
  const [hh, mm] = istTime.split(":").map((n) => parseInt(n, 10));
  let totalMin = hh * 60 + mm - 330; // -5h30m
  totalMin = ((totalMin % 1440) + 1440) % 1440;
  const utcH = Math.floor(totalMin / 60);
  const utcM = totalMin % 60;
  return {
    cron: `${utcM} ${utcH} * * *`,
    utcLabel: `${String(utcH).padStart(2, "0")}:${String(utcM).padStart(2, "0")} UTC`,
  };
}

function updateScheduleHint() {
  const ist = $("scheduleTimeInput").value || "09:30";
  const { cron, utcLabel } = istTimeToUtcCron(ist);
  $("scheduleUtcHint").textContent = `Cron: '${cron}' (${utcLabel})`;
}

// --- Load all data from GitHub ---
async function loadAll() {
  $("authStatus").textContent = "Connecting...";
  $("authStatus").className = "badge badge-info";

  const [contactsFile, subjFile, textFile, htmlFile, wfFile, resumeMeta] = await Promise.all([
    getFile(CONTACTS_PATH),
    getFile(SUBJECT_PATH).catch(() => ({ content: "" })),
    getFile(TEXT_PATH).catch(() => ({ content: "" })),
    getFile(HTML_PATH).catch(() => ({ content: "" })),
    getFile(WORKFLOW_PATH),
    ghFetch(`/contents/${RESUME_PATH}?ref=${encodeURIComponent(state.branch)}`).catch(() => null),
  ]);

  state.contacts = parseCsv(contactsFile.content);
  setContactsDirty(false);
  renderContacts();

  $("tplSubject").value = subjFile.content;
  $("tplText").value = textFile.content;
  $("tplHtml").value = htmlFile.content;
  $("htmlPreviewFrame").srcdoc = htmlFile.content;

  state.workflowRaw = wfFile.content;
  const cronMatch = wfFile.content.match(/cron:\s*['"]([^'"]+)['"]/);
  if (cronMatch) {
    $("scheduleTimeInput").value = utcCronToIstTime(cronMatch[1]);
  }
  updateScheduleHint();

  if (resumeMeta) {
    state.shas[RESUME_PATH] = resumeMeta.sha;
    $("resumeInfo").textContent = `${resumeMeta.name} (${(resumeMeta.size / 1024).toFixed(1)} KB)`;
    $("resumeLink").href = resumeMeta.html_url;
    $("resumeLink").classList.remove("hidden");
  } else {
    $("resumeInfo").textContent = "No resume.pdf found";
    $("resumeLink").classList.add("hidden");
  }

  $("authStatus").textContent = `Connected: ${state.repo}`;
  $("authStatus").className = "badge badge-ok";
  $("dashboard").classList.remove("hidden");
  $("disconnectBtn").classList.remove("hidden");
  refreshLatestRun();
}

// --- GitHub Actions dispatch & status polling ---
async function triggerWorkflow(inputs) {
  await ghFetch(`/actions/workflows/hr_mailer.yml/dispatches`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ref: state.branch, inputs }),
  });
  showToast(`Workflow triggered (${inputs.mode})! Waiting for runner...`);
  setTimeout(refreshLatestRun, 2500);
}

async function refreshLatestRun() {
  try {
    const data = await ghFetch(`/actions/workflows/hr_mailer.yml/runs?per_page=1`);
    const run = data.workflow_runs && data.workflow_runs[0];
    const box = $("workflowStatusBox");
    if (!run) {
      box.classList.add("hidden");
      return;
    }
    box.classList.remove("hidden");
    const statusText = run.status === "completed" ? `${run.status} (${run.conclusion})` : run.status;
    box.innerHTML = `
      <div class="inline-between">
        <span><strong>Latest Action Run:</strong> ${escapeHtml(statusText)}</span>
        <a href="${run.html_url}" target="_blank" class="link">View Logs ↗</a>
      </div>
    `;
    if (run.status !== "completed") {
      clearTimeout(state.pollTimer);
      state.pollTimer = setTimeout(refreshLatestRun, 5000);
    } else if (run.conclusion === "success") {
      // Refresh contacts CSV in case workflow updated sent statuses
      const contactsFile = await getFile(CONTACTS_PATH).catch(() => null);
      if (contactsFile && !state.contactsDirty) {
        state.contacts = parseCsv(contactsFile.content);
        renderContacts();
      }
    }
  } catch (err) {
    console.warn("Could not fetch workflow runs:", err);
  }
}

// --- Event listeners ---
$("connectBtn").addEventListener("click", async () => {
  state.repo = $("repoInput").value.trim();
  state.branch = $("branchInput").value.trim() || "main";
  state.token = $("tokenInput").value.trim();
  if (!state.repo || !state.token) {
    showToast("Please enter both repository and GitHub token.", true);
    return;
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ repo: state.repo, branch: state.branch, token: state.token }));
  try {
    await loadAll();
    showToast("Connected and loaded repository data!");
  } catch (e) {
    $("authStatus").textContent = "Connection Failed";
    $("authStatus").className = "badge badge-err";
    showToast(e.message, true);
  }
});

$("disconnectBtn").addEventListener("click", () => {
  localStorage.removeItem(STORAGE_KEY);
  state.token = "";
  $("tokenInput").value = "";
  $("dashboard").classList.add("hidden");
  $("disconnectBtn").classList.add("hidden");
  $("authStatus").textContent = "Not Connected";
  $("authStatus").className = "badge badge-muted";
});

$("contactsTableBody").addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const idx = parseInt(btn.dataset.idx, 10);
  const action = btn.dataset.action;
  const contact = state.contacts[idx];
  if (!contact) return;

  if (action === "toggle") {
    const isSkipped = (contact.status || "").toLowerCase() === "skipped";
    contact.status = isSkipped ? "pending" : "skipped";
    setContactsDirty(true);
    renderContacts();
  } else if (action === "remove") {
    state.contacts.splice(idx, 1);
    setContactsDirty(true);
    renderContacts();
  } else if (action === "send") {
    try {
      await triggerWorkflow({
        mode: "single",
        email: contact.email,
        name: contact.name || "",
        company: contact.company || "",
      });
    } catch (err) {
      showToast(err.message, true);
    }
  }
});

$("addContactForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const email = $("newEmail").value.trim();
  const name = $("newName").value.trim();
  const company = $("newCompany").value.trim();
  if (!email) return;
  state.contacts.unshift({ email, name, company, status: "pending", sent_at: "" });
  setContactsDirty(true);
  renderContacts();
  e.target.reset();
});

$("searchContacts").addEventListener("input", renderContacts);
$("statusFilter").addEventListener("change", renderContacts);

$("saveContactsBtn").addEventListener("click", async () => {
  try {
    const csv = serializeCsv(state.contacts);
    await putFile(CONTACTS_PATH, utf8ToBase64(csv), "chore: update hr_contacts.csv via web panel");
    setContactsDirty(false);
    showToast("Contacts saved to GitHub!");
  } catch (e) {
    showToast(e.message, true);
  }
});

$("quickSendForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await triggerWorkflow({
      mode: "single",
      email: $("quickEmail").value.trim(),
      name: $("quickName").value.trim(),
      company: $("quickCompany").value.trim(),
    });
  } catch (err) {
    showToast(err.message, true);
  }
});

$("runBatchBtn").addEventListener("click", () =>
  triggerWorkflow({ mode: "batch" }).catch((e) => showToast(e.message, true))
);
$("dryRunBtn").addEventListener("click", () =>
  triggerWorkflow({ mode: "dry-run" }).catch((e) => showToast(e.message, true))
);

$("tplHtml").addEventListener("input", () => {
  $("htmlPreviewFrame").srcdoc = $("tplHtml").value;
});

$("saveTemplatesBtn").addEventListener("click", async () => {
  try {
    await putFile(SUBJECT_PATH, utf8ToBase64($("tplSubject").value.trim() + "\n"), "chore: update email subject");
    await putFile(TEXT_PATH, utf8ToBase64($("tplText").value.trim() + "\n"), "chore: update plain text body");
    await putFile(HTML_PATH, utf8ToBase64($("tplHtml").value.trim() + "\n"), "chore: update html body");
    showToast("Templates saved to GitHub!");
  } catch (e) {
    showToast(e.message, true);
  }
});

$("uploadResumeBtn").addEventListener("click", () => {
  const file = $("resumeFileInput").files[0];
  if (!file) {
    showToast("Please choose a PDF file first.", true);
    return;
  }
  const reader = new FileReader();
  reader.onload = async () => {
    try {
      const b64 = reader.result.split(",")[1];
      await putFile(RESUME_PATH, b64, "chore: update resume.pdf via web panel");
      const meta = await ghFetch(`/contents/${RESUME_PATH}?ref=${encodeURIComponent(state.branch)}`);
      $("resumeInfo").textContent = `${meta.name} (${(meta.size / 1024).toFixed(1)} KB)`;
      showToast("Resume uploaded & committed to GitHub!");
    } catch (e) {
      showToast(e.message, true);
    }
  };
  reader.readAsDataURL(file);
});

$("scheduleTimeInput").addEventListener("input", updateScheduleHint);

$("saveScheduleBtn").addEventListener("click", async () => {
  const ist = $("scheduleTimeInput").value;
  if (!ist) return;
  const { cron, utcLabel } = istTimeToUtcCron(ist);
  const updated = state.workflowRaw.replace(
    /(\n\s*)#.*\n(\s*)-\s*cron:\s*['"][^'"]+['"]/,
    `$1# ${utcLabel} = ${ist} IST (Indian Standard Time, UTC+5:30)\n$2- cron: '${cron}'`
  );
  const finalYaml = updated === state.workflowRaw
    ? state.workflowRaw.replace(/cron:\s*['"][^'"]+['"]/, `cron: '${cron}'`)
    : updated;
  try {
    await putFile(WORKFLOW_PATH, utf8ToBase64(finalYaml), `chore: update schedule to ${ist} IST (${cron})`);
    state.workflowRaw = finalYaml;
    showToast(`Schedule updated to ${ist} IST!`);
  } catch (e) {
    showToast(e.message, true);
  }
});

// Auto-connect if saved in localStorage
window.addEventListener("DOMContentLoaded", () => {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (!saved) return;
  try {
    const cfg = JSON.parse(saved);
    $("repoInput").value = cfg.repo || "Abhii039/Automation";
    $("branchInput").value = cfg.branch || "main";
    $("tokenInput").value = cfg.token || "";
    if (cfg.token) $("connectBtn").click();
  } catch (_) {}
});

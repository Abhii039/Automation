const STORAGE_KEY = "hr_outreach_gh_cfg";
const THEME_KEY = "hr_outreach_theme";
const WORKFLOW_PATH = ".github/workflows/hr_mailer.yml";
const CONTACTS_PATH = "hr_contacts.csv";
const RESUME_PATH = "resume.pdf";
const SUBJECT_PATH = "templates/hr_subject.txt";
const TEXT_PATH = "templates/hr_email.txt";
const HTML_PATH = "templates/hr_email.html";

const TAB_META = {
  overview: ["Overview & Quick Send", "Monitor outreach metrics, trigger manual sends, and track GitHub Actions."],
  contacts: ["HR Contacts", "Enable, skip, add, remove, or individually email contacts in hr_contacts.csv."],
  templates: ["Email Templates", "Customize your subject line, plain-text fallback, and HTML email body."],
  schedule: ["Schedule & Resume", "Configure your daily IST send time and manage your attached resume.pdf."],
  settings: ["GitHub Settings", "Connect your repository using a Fine-Grained Personal Access Token."],
};

const state = {
  repo: "Abhii039/Automation",
  branch: "main",
  token: "",
  connected: false,
  contacts: [],
  contactsDirty: false,
  statusFilter: "all",
  shas: {},
  workflowRaw: "",
  pollTimer: null,
};

const $ = (id) => document.getElementById(id);

function showToast(msg, isError = false) {
  const el = $("toast");
  el.textContent = msg;
  el.style.borderLeftColor = isError ? "var(--danger)" : "var(--secondary)";
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 4000);
}

async function withLoading(btn, label, fn) {
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = label;
  try {
    return await fn();
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}

// --- Navigation ---
function switchTab(tab) {
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
  const [title, desc] = TAB_META[tab] || ["Outreach Studio", ""];
  $("pageTitle").textContent = title;
  $("pageDesc").textContent = desc;
}

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});
document.querySelectorAll("[data-goto]").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.goto));
});

// --- Theme ---
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem(THEME_KEY, theme);
}
$("themeToggleBtn").addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(cur === "dark" ? "light" : "dark");
});
applyTheme(localStorage.getItem(THEME_KEY) || "dark");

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

// --- GitHub API ---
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
  const body = { message, content: base64Content, branch: state.branch };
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
    Object.keys(c).forEach((k) => { if (!headers.includes(k)) headers.push(k); });
  });
  const esc = (v) => {
    const s = String(v ?? "");
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [headers.join(",")];
  contacts.forEach((c) => lines.push(headers.map((h) => esc(c[h] || "")).join(",")));
  return lines.join("\n") + "\n";
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// --- Contacts Rendering ---
function setContactsDirty(dirty) {
  state.contactsDirty = dirty;
  $("contactsDirtyBadge").classList.toggle("hidden", !dirty);
}

function renderStats() {
  const total = state.contacts.length;
  const pending = state.contacts.filter((c) => ["", "pending"].includes((c.status || "").toLowerCase())).length;
  const sent = state.contacts.filter((c) => (c.status || "").toLowerCase() === "sent").length;
  const skipped = state.contacts.filter((c) => (c.status || "").toLowerCase() === "skipped").length;

  $("kpiTotal").textContent = total;
  $("kpiPending").textContent = pending;
  $("kpiSent").textContent = sent;
  $("kpiSkipped").textContent = skipped;
  $("navPendingCount").textContent = pending;
}

function statusBadge(status) {
  const s = (status || "pending").toLowerCase();
  if (s === "sent") return `<span class="badge badge-ok">sent</span>`;
  if (s === "skipped") return `<span class="badge badge-warn">skipped</span>`;
  if (s.startsWith("error")) return `<span class="badge badge-err">${escapeHtml(status)}</span>`;
  return `<span class="badge badge-info">pending</span>`;
}

function renderContacts() {
  renderStats();
  const q = $("searchContacts").value.trim().toLowerCase();
  const filter = state.statusFilter;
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
    const initial = (c.name || c.email || "?").trim().charAt(0).toUpperCase();
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>
        <div class="contact-cell">
          <div class="avatar">${escapeHtml(initial)}</div>
          <div>
            <div class="contact-name">${escapeHtml(c.name || "Hiring Team")}</div>
            <div class="contact-email">${escapeHtml(c.email)}</div>
          </div>
        </div>
      </td>
      <td>${escapeHtml(c.company || "—")}</td>
      <td>${statusBadge(c.status)}</td>
      <td class="muted">${escapeHtml(c.sent_at || "—")}</td>
      <td style="text-align:right;">
        <div class="actions-row" style="justify-content:flex-end;">
          <button class="btn btn-sm btn-ghost" data-action="toggle" data-idx="${idx}">${isSkipped ? "Enable" : "Skip"}</button>
          <button class="btn btn-sm btn-primary" data-action="send" data-idx="${idx}">Send</button>
          <button class="btn btn-sm btn-danger" data-action="remove" data-idx="${idx}">Remove</button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

// --- Schedule IST <-> UTC ---
function utcCronToIstTime(cronExpr) {
  const parts = cronExpr.trim().split(/\s+/);
  if (parts.length < 2) return "09:30";
  const utcMin = parseInt(parts[0], 10);
  const utcHour = parseInt(parts[1], 10);
  if (Number.isNaN(utcMin) || Number.isNaN(utcHour)) return "09:30";
  let totalMin = utcHour * 60 + utcMin + 330;
  totalMin = ((totalMin % 1440) + 1440) % 1440;
  return `${String(Math.floor(totalMin / 60)).padStart(2, "0")}:${String(totalMin % 60).padStart(2, "0")}`;
}

function istTimeToUtcCron(istTime) {
  const [hh, mm] = istTime.split(":").map((n) => parseInt(n, 10));
  let totalMin = hh * 60 + mm - 330;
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
  $("overviewSchedule").textContent = `${ist} IST`;
}

// --- Load all repo data ---
async function loadAll() {
  $("authStatus").className = "conn-pill";
  $("authStatusText").textContent = "Connecting...";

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
  if (cronMatch) $("scheduleTimeInput").value = utcCronToIstTime(cronMatch[1]);
  updateScheduleHint();

  if (resumeMeta) {
    state.shas[RESUME_PATH] = resumeMeta.sha;
    const label = `${resumeMeta.name} (${(resumeMeta.size / 1024).toFixed(1)} KB)`;
    $("resumeInfo").textContent = label;
    $("overviewResume").textContent = label;
    $("resumeLink").href = resumeMeta.html_url;
    $("resumeLink").classList.remove("hidden");
  } else {
    $("resumeInfo").textContent = "No resume.pdf found";
    $("overviewResume").textContent = "None";
    $("resumeLink").classList.add("hidden");
  }

  state.connected = true;
  $("authStatus").className = "conn-pill conn-on";
  $("authStatusText").textContent = state.repo;
  $("notConnectedBanner").classList.add("hidden");
  $("overviewContent").classList.remove("hidden");
  $("disconnectBtn").classList.remove("hidden");
  $("refreshAllBtn").classList.remove("hidden");
  $("runBatchBtn").classList.remove("hidden");
  refreshLatestRun();
}

// --- Workflow dispatch & polling ---
async function triggerWorkflow(inputs) {
  await ghFetch(`/actions/workflows/hr_mailer.yml/dispatches`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ref: state.branch, inputs }),
  });
  showToast(`Workflow triggered (${inputs.mode})! Runner starting...`);
  setTimeout(refreshLatestRun, 2500);
}

async function refreshLatestRun() {
  try {
    const data = await ghFetch(`/actions/workflows/hr_mailer.yml/runs?per_page=1`);
    const run = data.workflow_runs && data.workflow_runs[0];
    const box = $("workflowStatusBox");
    if (!run) {
      box.innerHTML = `<span class="muted">No recent workflow runs found.</span>`;
      return;
    }
    const badgeCls =
      run.status !== "completed" ? "badge-info" :
      run.conclusion === "success" ? "badge-ok" : "badge-err";
    const statusLabel = run.status === "completed" ? `${run.status} (${run.conclusion})` : run.status;
    box.innerHTML = `
      <div class="inline-between">
        <div>
          <span class="badge ${badgeCls}">${escapeHtml(statusLabel)}</span>
          <div class="muted" style="margin-top:6px;">Triggered ${new Date(run.created_at).toLocaleString()}</div>
        </div>
        <a href="${run.html_url}" target="_blank" class="link">View Logs ↗</a>
      </div>
    `;
    if (run.status !== "completed") {
      clearTimeout(state.pollTimer);
      state.pollTimer = setTimeout(refreshLatestRun, 5000);
    } else if (run.conclusion === "success") {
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

// --- Event Listeners ---
$("connectBtn").addEventListener("click", async () => {
  state.repo = $("repoInput").value.trim();
  state.branch = $("branchInput").value.trim() || "main";
  state.token = $("tokenInput").value.trim();
  if (!state.repo || !state.token) {
    showToast("Please enter both repository and GitHub token.", true);
    return;
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ repo: state.repo, branch: state.branch, token: state.token }));
  await withLoading($("connectBtn"), "Connecting...", async () => {
    try {
      await loadAll();
      showToast("Connected and loaded repository!");
      switchTab("overview");
    } catch (e) {
      $("authStatus").className = "conn-pill conn-err";
      $("authStatusText").textContent = "Connection Failed";
      showToast(e.message, true);
    }
  });
});

$("disconnectBtn").addEventListener("click", () => {
  localStorage.removeItem(STORAGE_KEY);
  state.token = "";
  state.connected = false;
  $("tokenInput").value = "";
  $("notConnectedBanner").classList.remove("hidden");
  $("overviewContent").classList.add("hidden");
  $("disconnectBtn").classList.add("hidden");
  $("refreshAllBtn").classList.add("hidden");
  $("runBatchBtn").classList.add("hidden");
  $("authStatus").className = "conn-pill conn-off";
  $("authStatusText").textContent = "Not Connected";
  showToast("Disconnected.");
});

$("refreshAllBtn").addEventListener("click", () =>
  withLoading($("refreshAllBtn"), "Refreshing...", () => loadAll().then(() => showToast("Data refreshed!")))
);
$("refreshRunsBtn").addEventListener("click", refreshLatestRun);

$("statusPills").addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  document.querySelectorAll("#statusPills .pill").forEach((p) => p.classList.remove("active"));
  pill.classList.add("active");
  state.statusFilter = pill.dataset.filter;
  renderContacts();
});

$("searchContacts").addEventListener("input", renderContacts);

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
    if (!confirm(`Remove ${contact.email} from contacts?`)) return;
    state.contacts.splice(idx, 1);
    setContactsDirty(true);
    renderContacts();
  } else if (action === "send") {
    await withLoading(btn, "...", async () => {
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
    });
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
  showToast(`Added ${email} (click "Save Changes to GitHub" to commit).`);
});

$("saveContactsBtn").addEventListener("click", () =>
  withLoading($("saveContactsBtn"), "Saving...", async () => {
    try {
      const csv = serializeCsv(state.contacts);
      await putFile(CONTACTS_PATH, utf8ToBase64(csv), "chore: update hr_contacts.csv via web panel");
      setContactsDirty(false);
      showToast("Contacts saved to GitHub!");
    } catch (e) {
      showToast(e.message, true);
    }
  })
);

$("quickSendForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await withLoading($("quickSendBtn"), "Dispatching...", async () => {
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
});

$("runBatchBtn").addEventListener("click", () => {
  if (!confirm("Trigger daily HR batch email run now via GitHub Actions?")) return;
  withLoading($("runBatchBtn"), "Triggering...", () =>
    triggerWorkflow({ mode: "batch" }).catch((e) => showToast(e.message, true))
  );
});

$("dryRunBtn").addEventListener("click", () =>
  withLoading($("dryRunBtn"), "Triggering...", () =>
    triggerWorkflow({ mode: "dry-run" }).catch((e) => showToast(e.message, true))
  )
);

$("tplHtml").addEventListener("input", () => {
  $("htmlPreviewFrame").srcdoc = $("tplHtml").value;
});

document.querySelectorAll(".chip[data-copy]").forEach((chip) => {
  chip.addEventListener("click", () => {
    navigator.clipboard?.writeText(chip.dataset.copy);
    showToast(`Copied ${chip.dataset.copy}`);
  });
});

$("saveTemplatesBtn").addEventListener("click", () =>
  withLoading($("saveTemplatesBtn"), "Saving...", async () => {
    try {
      await putFile(SUBJECT_PATH, utf8ToBase64($("tplSubject").value.trim() + "\n"), "chore: update email subject");
      await putFile(TEXT_PATH, utf8ToBase64($("tplText").value.trim() + "\n"), "chore: update plain text body");
      await putFile(HTML_PATH, utf8ToBase64($("tplHtml").value.trim() + "\n"), "chore: update html body");
      showToast("Templates saved to GitHub!");
    } catch (e) {
      showToast(e.message, true);
    }
  })
);

// Resume dropzone + upload
const dropzone = $("resumeDropzone");
$("resumeFileInput").addEventListener("change", () => {
  const f = $("resumeFileInput").files[0];
  $("resumeFileName").textContent = f ? `Selected: ${f.name} (${(f.size / 1024).toFixed(1)} KB)` : "Click or drag & drop a new PDF here";
});
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files[0]) {
    $("resumeFileInput").files = e.dataTransfer.files;
    $("resumeFileInput").dispatchEvent(new Event("change"));
  }
});

$("uploadResumeBtn").addEventListener("click", () => {
  const file = $("resumeFileInput").files[0];
  if (!file) { showToast("Please select a PDF file first.", true); return; }
  const btn = $("uploadResumeBtn");
  const reader = new FileReader();
  reader.onload = async () => {
    await withLoading(btn, "Uploading...", async () => {
      try {
        const b64 = reader.result.split(",")[1];
        await putFile(RESUME_PATH, b64, "chore: update resume.pdf via web panel");
        const meta = await ghFetch(`/contents/${RESUME_PATH}?ref=${encodeURIComponent(state.branch)}`);
        const label = `${meta.name} (${(meta.size / 1024).toFixed(1)} KB)`;
        $("resumeInfo").textContent = label;
        $("overviewResume").textContent = label;
        showToast("Resume uploaded & committed to GitHub!");
      } catch (e) {
        showToast(e.message, true);
      }
    });
  };
  reader.readAsDataURL(file);
});

$("scheduleTimeInput").addEventListener("input", updateScheduleHint);

$("saveScheduleBtn").addEventListener("click", () =>
  withLoading($("saveScheduleBtn"), "Updating...", async () => {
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
  })
);

// Auto-connect on load
window.addEventListener("DOMContentLoaded", () => {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (!saved) {
    switchTab("settings");
    return;
  }
  try {
    const cfg = JSON.parse(saved);
    $("repoInput").value = cfg.repo || "Abhii039/Automation";
    $("branchInput").value = cfg.branch || "main";
    $("tokenInput").value = cfg.token || "";
    if (cfg.token) $("connectBtn").click();
    else switchTab("settings");
  } catch (_) {
    switchTab("settings");
  }
});

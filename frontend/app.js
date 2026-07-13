/* CONFIG is loaded from config.js before this script */
const API_EXTRACT = `${CONFIG.API_BASE}/api/documents/extract-text`;
const MAX_FILE_MB = 20;

const form        = document.getElementById("uploadForm");
const dropzone    = document.getElementById("dropzone");
const fileInput   = document.getElementById("fileInput");
const fileChip    = document.getElementById("fileChip");
const fileNameEl  = document.getElementById("fileName");
const fileMetaEl  = document.getElementById("fileMeta");
const runBtn      = document.getElementById("runBtn");
const statusLine  = document.getElementById("statusLine");
const pageTabs    = document.getElementById("pageTabs");
const consoleBody = document.getElementById("consoleBody");

let pagesData   = [];
let documentId  = null;   // set after a successful extract, used for review POST

const fieldDefinitions = [
  ["document_type",  "Document type"],
  ["vendor_name",    "Vendor name"],
  ["invoice_number", "Invoice number"],
  ["po_number",      "PO number"],
  ["invoice_date",   "Invoice date"],
  ["due_date",       "Due date"],
  ["currency",       "Currency"],
  ["subtotal",       "Subtotal"],
  ["tax",            "Tax / VAT"],
  ["total",          "Total amount"],
];

const reviewPanel    = document.getElementById("reviewPanel");
const fieldGrid      = document.getElementById("fieldGrid");
const lineItemsBody  = document.getElementById("lineItemsBody");
const reviewMessage  = document.getElementById("reviewMessage");

/* ── File selection ──────────────────────────────────────────────────────── */

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  if (file) selectFile(file);
});

["dragover", "dragleave", "drop"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.toggle("drag", evt === "dragover");
  });
});
dropzone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) { fileInput.files = e.dataTransfer.files; selectFile(file); }
});

function selectFile(file) {
  const sizeMB = file.size / (1024 * 1024);
  if (sizeMB > MAX_FILE_MB) {
    setStatus(`"${file.name}" is ${sizeMB.toFixed(1)} MB — limit is ${MAX_FILE_MB} MB.`, "error");
    runBtn.disabled = true;
    return;
  }
  fileNameEl.textContent = file.name;
  fileMetaEl.textContent = `${sizeMB.toFixed(2)} MB · ${file.type || "unknown type"}`;
  fileChip.hidden = false;
  runBtn.disabled = false;
  setStatus("");
  resetPipeline();
}

/* ── Pipeline stepper ────────────────────────────────────────────────────── */

function setStep(step, state) {
  const el = document.querySelector(`.step[data-step="${step}"] .step-state`);
  if (el) el.dataset.state = state;
}

function resetPipeline() {
  ["upload", "rasterize", "ocr", "extract"].forEach((s) => setStep(s, "pending"));
  reviewPanel.hidden = true;
  reviewMessage.textContent = "";
  documentId = null;
}

/* ── Status line ─────────────────────────────────────────────────────────── */

function setStatus(msg, kind) {
  statusLine.textContent = msg;
  statusLine.className = "status-line" + (kind ? " " + kind : "");
}

/* ── Upload & extract ────────────────────────────────────────────────────── */

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;

  runBtn.disabled = true;
  resetPipeline();
  setStep("upload", "done");
  setStep("rasterize", "active");
  setStep("ocr", "active");
  setStep("extract", "active");
  setStatus("Uploading and processing…");
  renderEmptyConsole("Reading document…");

  const startedAt = performance.now();
  const formData  = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(API_EXTRACT, { method: "POST", body: formData });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Request failed (${res.status})`);
    }

    const data    = await res.json();
    const elapsed = ((performance.now() - startedAt) / 1000).toFixed(1);

    documentId = data.document_id;

    setStep("rasterize", "done");
    setStep("ocr",       "done");
    setStep("extract",   "done");
    setStatus(`Done — ${data.page_count} page(s) read in ${elapsed}s.`, "success");

    pagesData = data.pages;
    renderPageTabs();
    renderPage(0);
    renderReviewForm(data.fields || {}, data.line_items || []);
  } catch (err) {
    setStep("rasterize", "pending");
    setStep("ocr",       "pending");
    setStep("extract",   "pending");
    setStatus("Error: " + err.message, "error");
    renderEmptyConsole("Nothing to show — the last run failed.");
  } finally {
    runBtn.disabled = false;
  }
});

/* ── Review form ─────────────────────────────────────────────────────────── */

function renderReviewForm(fields, lineItems) {
  fieldGrid.innerHTML = fieldDefinitions.map(([name, label]) => `
    <label class="field">
      <span>${label}</span>
      <input name="${name}" value="${escapeHtml(fields[name] || "")}" placeholder="Not detected">
    </label>
  `).join("");

  lineItemsBody.innerHTML = "";
  (lineItems.length ? lineItems : [{}]).forEach(addLineItem);

  reviewPanel.hidden = false;
  reviewPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function addLineItem(item = {}) {
  const row = document.createElement("tr");
  row.innerHTML = `
    <td><input value="${escapeHtml(item.description || "")}" placeholder="Item description"></td>
    <td><input type="number" min="0" step="any" value="${item.quantity || ""}"></td>
    <td><input type="number" min="0" step="0.01" value="${item.unit_price || ""}"></td>
    <td><input type="number" min="0" step="0.01" value="${item.amount || ""}"></td>
    <td><button type="button" class="remove-row" aria-label="Remove line">&times;</button></td>
  `;
  row.querySelector(".remove-row").addEventListener("click", () => row.remove());
  lineItemsBody.appendChild(row);
}

document.getElementById("addItemBtn").addEventListener("click", () => addLineItem());

document.getElementById("reviewForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  if (!documentId) {
    reviewMessage.textContent = "No document loaded — please upload a file first.";
    reviewMessage.className = "review-message error";
    return;
  }

  // Collect fields from the form inputs
  const fields = {};
  fieldDefinitions.forEach(([name]) => {
    const input = fieldGrid.querySelector(`input[name="${name}"]`);
    if (input) fields[name] = input.value.trim();
  });

  // Collect line items from the table rows
  const lineItems = [];
  lineItemsBody.querySelectorAll("tr").forEach((row) => {
    const inputs = row.querySelectorAll("input");
    if (inputs.length >= 4) {
      lineItems.push({
        description: inputs[0].value.trim(),
        quantity:    inputs[1].value.trim(),
        unit_price:  inputs[2].value.trim(),
        amount:      inputs[3].value.trim(),
      });
    }
  });

  const confirmBtn = document.querySelector(".confirm-btn");
  confirmBtn.disabled = true;
  reviewMessage.textContent = "Saving…";
  reviewMessage.className = "review-message";

  try {
    const res = await fetch(
      `${CONFIG.API_BASE}/api/documents/${documentId}/review`,
      {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ fields, line_items: lineItems }),
      }
    );

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Save failed (${res.status})`);
    }

    reviewMessage.textContent = "Review saved. Data is confirmed and ready for D365 submission (Stage 4).";
    reviewMessage.className = "review-message success";
  } catch (err) {
    reviewMessage.textContent = "Error saving review: " + err.message;
    reviewMessage.className = "review-message error";
  } finally {
    confirmBtn.disabled = false;
  }
});

/* ── Console rendering ───────────────────────────────────────────────────── */

function renderEmptyConsole(message) {
  consoleBody.innerHTML = `<div class="empty-state"><p>${escapeHtml(message)}</p></div>`;
  pageTabs.innerHTML = "";
}

function renderPageTabs() {
  pageTabs.innerHTML = "";
  if (pagesData.length <= 1) return;
  pagesData.forEach((p, i) => {
    const btn = document.createElement("button");
    btn.className = "page-tab" + (i === 0 ? " active" : "");
    btn.type = "button";
    btn.textContent = `Page ${p.page}`;
    btn.addEventListener("click", () => {
      document.querySelectorAll(".page-tab").forEach((t) => t.classList.remove("active"));
      btn.classList.add("active");
      renderPage(i);
    });
    pageTabs.appendChild(btn);
  });
}

function renderPage(index) {
  const page = pagesData[index];
  if (!page) return;
  const lines = (page.text || "(no text detected on this page)").split("\n");
  consoleBody.innerHTML = lines
    .map((line, i) =>
      `<div class="log-line"><span class="ln">${i + 1}</span><span>${escapeHtml(line) || "&nbsp;"}</span></div>`
    )
    .join("");
}

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (m) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m])
  );
}

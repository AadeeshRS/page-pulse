// Utility: Get DOM elements by ID 
const $ = (id) => document.getElementById(id);

// Preset chip helper 
function setPreset(url) {
    $("url-input").value = url;
    $("url-input").focus();
}

// Show / Hide UI sections 
function showSection(name) {
    // Hide all dynamic sections first
    $("loading").style.display = "none";
    $("error-box").style.display = "none";
    $("report").style.display = "none";

    if (name === "loading") {
        $("loading").style.display = "flex";
    } else if (name === "error") {
        $("error-box").style.display = "flex";
    } else if (name === "report") {
        // Reset animation so it replays on every new audit
        $("report").style.animation = "none";
        $("report").offsetHeight;  // Trigger reflow (forces browser to reset the animation)
        $("report").style.animation = "";
        $("report").style.display = "block";
    }
}

// Status code helper 
function statusInfo(code) {
    if (code >= 200 && code < 300) return { text: "OK", cls: "status-2xx" };
    if (code >= 300 && code < 400) return { text: "Redirect", cls: "status-3xx" };
    if (code >= 400 && code < 500) return { text: "Client Error", cls: "status-4xx" };
    if (code >= 500) return { text: "Server Error", cls: "status-5xx" };
    return { text: "Unknown", cls: "" };
}

// Response time rating 
function timeRating(ms) {
    if (ms < 300) return "🟢 Fast";
    if (ms < 1000) return "🟡 Moderate";
    return "🔴 Slow";
}

// H1 tag note 
function h1Note(count) {
    if (count === 0) return "⚠️ Missing — bad for SEO";
    if (count === 1) return "✅ Perfect — one H1";
    return `⚠️ ${count} H1s — too many for SEO`;
}

// Badge helper: updates an existing element in place (preserves its id in the DOM)
function updateBadge(id, text, color) {
    const el = document.getElementById(id);
    if (!el) return;
    el.className   = `badge badge-${color}`;
    el.textContent = text;
}

// Render the full report into the DOM 
function renderReport(data) {
    // Report header 
    const anchor = $("report-link");
    anchor.href = data.url;
    anchor.textContent = data.url;
    $("report-timestamp").textContent = `Audited at ${new Date().toLocaleTimeString()}`;

    // HTTP Status card 
    const { text: statusText, cls: statusCls } = statusInfo(data.status_code);
    $("metric-status").textContent = data.status_code;
    $("metric-status").className = `card-value ${statusCls}`;
    $("metric-status-text").textContent = statusText;

    // Response Time card 
    $("metric-time").textContent = `${data.response_time_ms}ms`;
    $("metric-time-rating").textContent = timeRating(data.response_time_ms);

    // Word Count card 
    $("metric-words").textContent = data.word_count.toLocaleString();

    // H1 Count card 
    $("metric-h1").textContent = data.h1_count;
    $("metric-h1-note").textContent = h1Note(data.h1_count);

    // Page Title detail card
    if (data.title) {
        $("detail-title").textContent = data.title;
        updateBadge("badge-title", "✓ Found", "green");
    } else {
        $("detail-title").textContent = "No <title> tag found on this page.";
        updateBadge("badge-title", "✗ Missing", "red");
    }

    // Meta Description detail card
    if (data.meta_description) {
        $("detail-meta").textContent = data.meta_description;
        const charCount = data.meta_description.length;
        const metaColor = charCount < 50 ? "yellow" : charCount <= 160 ? "green" : "yellow";
        updateBadge("badge-meta", `✓ ${charCount} chars`, metaColor);
    } else {
        $("detail-meta").textContent = "No meta description found on this page.";
        updateBadge("badge-meta", "✗ Missing", "red");
    }

    // Missing Alt Images detail card
    const altSection   = $("alt-section");
    const missingCount = data.images_missing_alt_count;
    updateBadge("badge-alt", missingCount === 0 ? "✓ All Good" : `✗ ${missingCount} missing`, missingCount === 0 ? "green" : "red");

    if (missingCount === 0) {
        altSection.innerHTML = `<p class="detail-value" style="color: var(--accent-green);">
      ✅ All images have alt text — great accessibility!
    </p>`;
    } else {
        const items = data.images_missing_alt
            .slice(0, 10)  // Show maximum 10 to keep UI clean
            .map(src => `
        <div class="alt-item">
          <span class="alt-item-icon">🖼️</span>
          <span class="alt-item-url">${escapeHtml(src)}</span>
        </div>
      `).join("");

        const extra = missingCount > 10
            ? `<p style="font-size:12px; color:var(--text-muted); margin-top:8px;">
          …and ${missingCount - 10} more images.
         </p>`
            : "";

        altSection.innerHTML = items + extra;
    }

    showSection("report");
}

// Security: escape HTML to prevent XSS from external content 
function escapeHtml(str) {
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

// Main: Run Audit 
async function runAudit() {
    const urlInput = $("url-input");
    const url = urlInput.value.trim();

    // Basic client-side check before even calling the API
    if (!url) {
        urlInput.focus();
        urlInput.style.border = "1px solid var(--accent-red)";
        setTimeout(() => urlInput.style.border = "", 1200);
        return;
    }

    // Disable button and show loading state
    const btn = $("audit-btn");
    btn.disabled = true;
    $("btn-text").textContent = "Auditing…";
    $("btn-icon").textContent = "⏳";
    $("loading-url").textContent = url;
    showSection("loading");

    try {
        const response = await fetch("/api/audit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url })
        });

        let data;
        try {
            data = await response.json();
        } catch {
            $("error-title").textContent = "Server Error";
            $("error-detail").textContent = `Flask returned an unexpected response (HTTP ${response.status}). Check your terminal for the traceback.`;
            showSection("error");
            return;
        }

        if (!response.ok) {
            // API returned an error
            $("error-title").textContent = data.error || "Audit Failed";
            $("error-detail").textContent = data.details || "An unexpected error occurred. Please try again.";
            showSection("error");
            return;
        }

        renderReport(data);

    } catch (err) {
        // Network-level error 
        $("error-title").textContent = "Network Error";
        $("error-detail").textContent = "Could not reach the Page Pulse server. Is Flask running?";
        showSection("error");

    } finally {

        btn.disabled = false;
        $("btn-text").textContent = "Audit";
        $("btn-icon").textContent = "🔍";
    }
}

$("url-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") runAudit();
});

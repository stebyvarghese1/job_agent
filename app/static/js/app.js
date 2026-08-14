// CareerFlow — AI Job Application Agent Frontend Manager

// Application State
const state = {
    profile: null,
    facts: [],
    applications: [],
    config: null,
    activeTaskId: null,
    pollingInterval: null
};

// DOM Content Loaded
document.addEventListener("DOMContentLoaded", () => {
    initSPA();
    loadConfig();
    loadProfile();
    loadApplications();
    setupEventListeners();
    startWorkerStatusPolling();
});

// Single Page Application Router
function initSPA() {
    window.addEventListener("hashchange", handleRouting);
    handleRouting(); // Trigger on initial load
}

function handleRouting() {
    let hash = window.location.hash || "#dashboard";
    const pageId = hash.replace("#", "");
    
    // Deactivate all nav links and pages
    document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
    document.querySelectorAll(".page-section").forEach(page => page.classList.remove("active"));
    
    // Activate target nav link and page
    const targetNavLink = document.getElementById(`nav-${pageId}`);
    const targetPage = document.getElementById(`page-${pageId}`);
    
    if (targetNavLink && targetPage) {
        targetNavLink.classList.add("active");
        targetPage.classList.add("active");
    } else {
        // Fallback to dashboard
        document.getElementById("nav-dashboard").classList.add("active");
        document.getElementById("page-dashboard").classList.add("active");
        window.location.hash = "#dashboard";
    }

    // Close any drawers when routing
    closeDrawer();
}

function navigateToPage(pageId) {
    window.location.hash = `#${pageId}`;
}

// Fetch System Config
async function loadConfig() {
    try {
        const response = await fetch("/api/config");
        if (response.ok) {
            const config = await response.json();
            state.config = config;
            renderConfig();
        }
    } catch (err) {
        console.error("Failed to load config:", err);
    }
}

function renderConfig() {
    if (!state.config) return;
    
    // Render in settings tab
    const providerBadge = document.getElementById("setting-llm-provider");
    const dbBadge = document.getElementById("setting-db-mode");
    const storageBadge = document.getElementById("setting-storage-mode");
    
    if (providerBadge) {
        providerBadge.textContent = state.config.llm_provider.toUpperCase();
        providerBadge.className = `badge active`;
    }
    
    if (dbBadge) {
        dbBadge.textContent = state.config.db_mode.toUpperCase();
    }
    
    if (storageBadge) {
        storageBadge.textContent = state.config.storage_mode === "supabase" ? "SUPABASE STORAGE" : "LOCAL STORAGE";
    }
}

// Load Candidate Profile
async function loadProfile() {
    try {
        const response = await fetch("/api/profile");
        if (response.ok) {
            const data = await response.json();
            state.profile = data.profile;
            state.facts = data.facts;
            renderProfile();
        }
    } catch (err) {
        console.error("Failed to load profile:", err);
    }
}

function renderProfile() {
    const badgeName = document.getElementById("badge-user-name");
    const badgeEmail = document.getElementById("badge-user-email");
    const parsedContainer = document.getElementById("parsed-profile-content");
    const factsContainer = document.getElementById("facts-list-container");

    // Default badge
    if (state.profile) {
        badgeName.textContent = state.profile.name || "Job Seeker";
        badgeEmail.textContent = state.profile.email || "seeker@career.flow";
    } else {
        badgeName.textContent = "Guest User";
        badgeEmail.textContent = "Upload resume to begin";
    }

    // Render Facts List
    if (factsContainer) {
        if (state.facts && state.facts.length > 0) {
            factsContainer.innerHTML = "";
            state.facts.forEach(fact => {
                const factCard = document.createElement("div");
                factCard.className = "fact-item-card";
                factCard.innerHTML = `
                    <div class="fact-left-side">
                        <label class="fact-check-wrapper">
                            <input type="checkbox" ${fact.verified ? "checked" : ""} onchange="toggleFactVerification(${fact.id}, this.checked)">
                            <i class="fa-regular ${fact.verified ? "fa-circle-check" : "fa-circle"}"></i>
                        </label>
                        <div class="fact-content-block">
                            <span class="fact-badge">${fact.category}</span>
                            <p>${fact.fact}</p>
                        </div>
                    </div>
                    <button class="fact-delete-btn" onclick="deleteFact(${fact.id})" title="Delete fact">
                        <i class="fa-regular fa-trash-can"></i>
                    </button>
                `;
                factsContainer.appendChild(factCard);
            });
        } else {
            factsContainer.innerHTML = `
                <div class="empty-state-small">
                    <i class="fa-solid fa-file-invoice"></i>
                    <p>No facts in Candidate Truth Layer yet. Upload your resume PDF to extract facts automatically.</p>
                </div>
            `;
        }
    }

    // Render Parsed Details
    if (parsedContainer) {
        if (state.profile) {
            let html = `
                <div class="profile-data-row">
                    <span class="label">Full Name</span>
                    <span class="value">${state.profile.name || "Not Specified"}</span>
                </div>
                <div class="profile-data-row">
                    <span class="label">Email Address</span>
                    <span class="value">${state.profile.email || "Not Specified"}</span>
                </div>
                
                <h3 class="profile-section-title">Skills Overview</h3>
                <ul class="profile-bullet-list">
            `;
            
            const skills = state.profile.skills || [];
            if (skills.length > 0) {
                skills.forEach(s => html += `<li>${s}</li>`);
            } else {
                html += `<li>No skills parsed</li>`;
            }
            html += `</ul>`;

            // Education
            html += `<h3 class="profile-section-title">Education</h3>`;
            const education = state.profile.education || [];
            if (education.length > 0) {
                education.forEach(edu => {
                    html += `
                        <div class="profile-data-row" style="margin-bottom: 0.8rem;">
                            <span class="value" style="font-weight: 600;">${edu.degree}</span>
                            <span class="label">${edu.institution} (${edu.year})</span>
                        </div>
                    `;
                });
            } else {
                html += `<p style="font-size:0.85rem; color:var(--text-muted);">No education parsed</p>`;
            }

            // Experience
            html += `<h3 class="profile-section-title">Work Experience</h3>`;
            const experience = state.profile.experience || [];
            if (experience.length > 0) {
                experience.forEach(exp => {
                    html += `
                        <div class="profile-data-row" style="margin-bottom: 0.8rem;">
                            <span class="value" style="font-weight: 600;">${exp.position}</span>
                            <span class="label" style="margin-bottom: 0.2rem;">${exp.company} | ${exp.duration}</span>
                            <p style="font-size:0.8rem; color:var(--text-muted); line-height: 1.4;">${exp.description}</p>
                        </div>
                    `;
                });
            } else {
                html += `<p style="font-size:0.85rem; color:var(--text-muted);">No experience parsed</p>`;
            }

            parsedContainer.innerHTML = html;
        } else {
            parsedContainer.innerHTML = `
                <div class="empty-state-small">
                    <i class="fa-solid fa-user-ninja"></i>
                    <p>Please upload a resume PDF to view structural details.</p>
                </div>
            `;
        }
    }
}

// Load Application History
async function loadApplications() {
    try {
        const response = await fetch("/api/applications");
        if (response.ok) {
            const apps = await response.json();
            state.applications = apps;
            renderApplications("all");
            renderDashboardStats();
        }
    } catch (err) {
        console.error("Failed to load applications:", err);
    }
}

function renderApplications(filterStatus) {
    const historyContainer = document.getElementById("history-list-container");
    const recentAppsContainer = document.getElementById("dashboard-recent-apps");
    if (!historyContainer) return;

    let filteredApps = state.applications;
    if (filterStatus && filterStatus !== "all") {
        filteredApps = state.applications.filter(app => app.status === filterStatus);
    }

    // Render in History view
    if (filteredApps.length > 0) {
        historyContainer.innerHTML = "";
        filteredApps.forEach(app => {
            const dateStr = app.applied_at ? new Date(app.applied_at).toLocaleDateString() : "Not applied yet";
            const appCard = document.createElement("div");
            appCard.className = "history-item-card";
            appCard.onclick = () => openApplicationDetails(app.id);
            appCard.innerHTML = `
                <div class="history-item-left">
                    <div class="history-score-badge">
                        <span class="num">${app.match_score || 0}%</span>
                        <span class="lbl">Match</span>
                    </div>
                    <div class="history-job-info">
                        <h3>${app.position_name}</h3>
                        <p>${app.company_name} <span class="bullet"></span> ${app.job_url.startsWith("http") ? "URL Application" : "Manual Import"}</p>
                    </div>
                </div>
                <div class="history-item-right">
                    <span class="app-status-pill ${app.status.toLowerCase()}">${app.status}</span>
                    <i class="fa-solid fa-chevron-right"></i>
                </div>
            `;
            historyContainer.appendChild(appCard);
        });
    } else {
        historyContainer.innerHTML = `
            <div class="empty-state">
                <i class="fa-solid fa-folder-open"></i>
                <h3>No applications found</h3>
                <p>There are no jobs matching the filter <strong>"${filterStatus}"</strong> in your pipeline.</p>
            </div>
        `;
    }

    // Render in Dashboard Recent list (up to 4 items)
    if (recentAppsContainer) {
        if (state.applications.length > 0) {
            recentAppsContainer.innerHTML = "";
            state.applications.slice(0, 4).forEach(app => {
                const row = document.createElement("div");
                row.className = "recent-app-row";
                row.onclick = () => {
                    navigateToPage("history");
                    openApplicationDetails(app.id);
                };
                row.innerHTML = `
                    <div class="recent-app-left">
                        <h4>${app.position_name}</h4>
                        <span>${app.company_name}</span>
                    </div>
                    <div class="recent-app-right">
                        <span class="recent-app-score">${app.match_score || 0}% Match</span>
                        <span class="recent-app-status ${app.status.toLowerCase()}">${app.status}</span>
                    </div>
                `;
                recentAppsContainer.appendChild(row);
            });
        } else {
            recentAppsContainer.innerHTML = `
                <div class="empty-state-small">
                    <i class="fa-solid fa-folder-open"></i>
                    <p>No recent jobs processed.</p>
                </div>
            `;
        }
    }
}

function renderDashboardStats() {
    const statDiscovered = document.getElementById("stat-discovered");
    const statStrong = document.getElementById("stat-strong");
    const statSubmitted = document.getElementById("stat-submitted");

    if (statDiscovered) statDiscovered.textContent = state.applications.length;
    
    if (statStrong) {
        const strongMatches = state.applications.filter(app => (app.match_score || 0) >= 80).length;
        statStrong.textContent = strongMatches;
    }
    
    if (statSubmitted) {
        const submitted = state.applications.filter(app => app.status === "SUBMITTED").length;
        statSubmitted.textContent = submitted;
    }
}

// Background Worker Status Polling
function startWorkerStatusPolling() {
    if (state.pollingInterval) clearInterval(state.pollingInterval);
    
    state.pollingInterval = setInterval(async () => {
        try {
            const response = await fetch("/api/worker/status");
            if (response.ok) {
                const status = await response.json();
                renderWorkerStatus(status);
            }
        } catch (err) {
            console.error("Worker polling failed:", err);
        }
    }, 1500);
}

function renderWorkerStatus(status) {
    const banner = document.getElementById("worker-status-banner");
    const statQueue = document.getElementById("stat-queue");
    
    const monitorIdle = document.getElementById("monitor-idle-state");
    const monitorActive = document.getElementById("monitor-active-state");
    const monitorBadge = document.getElementById("monitor-badge");
    const activeTaskTitle = document.getElementById("active-task-title");
    const activeTaskCompany = document.getElementById("active-task-company");
    const activeTaskStep = document.getElementById("active-task-step");
    const activeTaskPercent = document.getElementById("active-task-percent");
    const activeTaskProgress = document.getElementById("active-task-progress");
    const activeTaskMessage = document.getElementById("active-task-message");

    if (statQueue) {
        statQueue.textContent = status.queue_size;
    }

    if (banner) {
        if (status.running) {
            banner.innerHTML = `<span class="dot"></span> Agent Running`;
            banner.className = "status-indicator running";
        } else {
            banner.innerHTML = `<span class="dot" style="background:#ef4444; box-shadow:0 0 8px #ef4444;"></span> Agent Offline`;
            banner.className = "status-indicator";
        }
    }

    if (status.active_task) {
        // Agent is processing
        if (monitorIdle) monitorIdle.classList.add("hidden");
        if (monitorActive) monitorActive.classList.remove("hidden");
        
        if (monitorBadge) {
            monitorBadge.textContent = status.active_task.step;
            monitorBadge.className = "badge active";
        }
        
        // Find matching application details if loaded
        const app = state.applications.find(a => a.id === status.active_task.app_id);
        if (app) {
            if (activeTaskTitle) activeTaskTitle.textContent = app.position_name;
            if (activeTaskCompany) activeTaskCompany.textContent = app.company_name;
        } else {
            if (activeTaskTitle) activeTaskTitle.textContent = "Processing Application...";
            if (activeTaskCompany) activeTaskCompany.textContent = `Queue ID #${status.active_task.app_id}`;
        }

        if (activeTaskStep) activeTaskStep.textContent = status.active_task.step;
        if (activeTaskPercent) activeTaskPercent.textContent = `${status.active_task.progress}%`;
        if (activeTaskProgress) activeTaskProgress.style.width = `${status.active_task.progress}%`;
        if (activeTaskMessage) activeTaskMessage.textContent = status.active_task.message;
        
        // If active task was finished but we haven't reloaded
        if (status.active_task.progress === 100) {
            // Trigger refresh
            loadApplications();
        }
    } else {
        // Agent is IDLE
        if (monitorIdle) monitorIdle.classList.remove("hidden");
        if (monitorActive) monitorActive.classList.add("hidden");
        if (monitorBadge) {
            monitorBadge.textContent = "IDLE";
            monitorBadge.className = "badge";
        }
    }
}

// Facts Operations
async function toggleFactVerification(factId, isChecked) {
    try {
        const response = await fetch(`/api/profile/facts/${factId}/verify`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ verified: isChecked })
        });
        if (response.ok) {
            loadProfile(); // Reload
        }
    } catch (err) {
        console.error("Failed to verify fact:", err);
    }
}

async function deleteFact(factId) {
    if (!confirm("Are you sure you want to delete this fact from your Candidate Truth Layer?")) return;
    
    try {
        const response = await fetch(`/api/profile/facts/${factId}`, {
            method: "DELETE"
        });
        if (response.ok) {
            loadProfile(); // Reload
        }
    } catch (err) {
        console.error("Failed to delete fact:", err);
    }
}

// Application Details Drawer
async function openApplicationDetails(appId) {
    const drawer = document.getElementById("application-details-drawer");
    if (!drawer) return;

    // Reset drawer tabs and pane visibility
    document.querySelectorAll(".drawer-tabs .tab-item").forEach(t => t.classList.remove("active"));
    document.querySelector(".drawer-tabs .tab-item[data-tab='summary']").classList.add("active");
    document.querySelectorAll(".drawer-body .tab-pane").forEach(p => p.classList.remove("active"));
    document.getElementById("tab-summary").classList.add("active");

    try {
        const response = await fetch(`/api/applications/${appId}`);
        if (response.ok) {
            const data = await response.json();
            renderApplicationDrawer(data);
            drawer.classList.remove("hidden");
        }
    } catch (err) {
        console.error("Failed to load application details:", err);
    }
}

function closeDrawer() {
    const drawer = document.getElementById("application-details-drawer");
    if (drawer) drawer.classList.add("hidden");
}

function renderApplicationDrawer(data) {
    const app = data.application;
    const match = data.match;
    const documents = data.documents;
    const events = data.events;

    // Headings
    document.getElementById("drawer-job-title").textContent = app.position_name;
    document.getElementById("drawer-company-name").textContent = app.company_name;

    // Match Score Circular Animate
    const scoreVal = app.match_score || 0;
    document.getElementById("drawer-score-number").textContent = `${scoreVal}%`;
    
    // Circular progress stroke dash array
    const strokeDash = `${scoreVal}, 100`;
    document.getElementById("drawer-svg-score").setAttribute("stroke-dasharray", strokeDash);

    // Match Analysis Text
    const analysisText = document.getElementById("drawer-match-analysis");
    if (analysisText) {
        analysisText.textContent = match ? match.analysis : "No matching engine analysis available yet.";
    }

    // Matched/Missing Skills bullet list
    const matchedList = document.getElementById("drawer-matched-skills");
    const missingList = document.getElementById("drawer-missing-skills");

    if (matchedList) {
        matchedList.innerHTML = "";
        const skills = match ? match.matched_skills : [];
        if (skills.length > 0) {
            skills.forEach(s => matchedList.innerHTML += `<li><i class="fa-solid fa-check text-green"></i> ${s}</li>`);
        } else {
            matchedList.innerHTML = `<li>No matching skills detected</li>`;
        }
    }

    if (missingList) {
        missingList.innerHTML = "";
        const skills = match ? match.missing_skills : [];
        if (skills.length > 0) {
            skills.forEach(s => missingList.innerHTML += `<li><i class="fa-solid fa-triangle-exclamation text-orange"></i> ${s}</li>`);
        } else {
            missingList.innerHTML = `<li><i class="fa-solid fa-circle-check text-green"></i> All skills satisfied!</li>`;
        }
    }

    // Action button
    const actionPanel = document.getElementById("drawer-actions-panel");
    if (actionPanel) {
        actionPanel.innerHTML = "";
        if (app.status === "READY") {
            actionPanel.innerHTML = `
                <button class="btn btn-success w-full" onclick="submitApplicationAction(${app.id})">
                    <i class="fa-solid fa-paper-plane"></i> Submit Application & Record File Diffs
                </button>
            `;
        } else if (app.status === "SUBMITTED") {
            const dateStr = app.applied_at ? new Date(app.applied_at).toLocaleString() : "Recently";
            actionPanel.innerHTML = `
                <div class="status-indicator running w-full" style="justify-content:center; padding:1rem; border-radius:12px;">
                    <i class="fa-solid fa-circle-check"></i> Application Submitted on ${dateStr}
                </div>
            `;
        } else if (app.status === "FAILED") {
            actionPanel.innerHTML = `
                <div class="status-indicator w-full" style="justify-content:center; padding:1rem; border-radius:12px; background:rgba(239,68,68,0.1); color:var(--color-danger); border-color:rgba(239,68,68,0.2);">
                    <i class="fa-solid fa-triangle-exclamation"></i> Application Tailoring Failed. Check Audit Logs.
                </div>
            `;
        } else {
            actionPanel.innerHTML = `
                <button class="btn btn-secondary w-full" disabled>
                    <i class="fa-solid fa-hourglass-half"></i> Processing State: ${app.status}
                </button>
            `;
        }
    }

    // Audit logs timeline
    const timeline = document.getElementById("drawer-audit-timeline");
    if (timeline) {
        timeline.innerHTML = "";
        if (events && events.length > 0) {
            events.forEach(e => {
                const item = document.createElement("div");
                const timeStr = new Date(e.created_at).toLocaleTimeString();
                
                let isSuccess = "success";
                if (e.event_type.includes("FAILED")) isSuccess = "failed";
                
                item.className = `timeline-item ${isSuccess}`;
                item.innerHTML = `
                    <span class="timeline-time">${timeStr}</span>
                    <h4 class="timeline-title">${e.event_type}</h4>
                    <p class="timeline-desc">${e.message}</p>
                `;
                timeline.appendChild(item);
            });
        } else {
            timeline.innerHTML = `<p>No event audits available.</p>`;
        }
    }

    // Trigger loads of documents previews
    loadDocumentPreview(app.id, "resume");
    loadDocumentPreview(app.id, "cover_letter");
}

async function loadDocumentPreview(appId, docType) {
    const targetElementId = docType === "resume" ? "preview-resume-text" : "preview-cover-text";
    const element = document.getElementById(targetElementId);
    if (!element) return;
    
    element.textContent = "Loading tailored document...";
    
    try {
        const response = await fetch(`/api/applications/${appId}/documents/${docType}`);
        if (response.ok) {
            const text = await response.text();
            element.textContent = text;
        } else {
            element.textContent = `Tailored ${docType === "resume" ? "Resume" : "Cover Letter"} is not generated yet or failed.`;
        }
    } catch (err) {
        element.textContent = `Error loading document: ${err}`;
    }
}

async function submitApplicationAction(appId) {
    if (!confirm("Have you reviewed the tailored resume and cover letter? Click OK to mark this application as Submitted.")) return;
    
    try {
        const response = await fetch(`/api/applications/${appId}/submit`, {
            method: "POST"
        });
        if (response.ok) {
            // Reload and reopen details
            await loadApplications();
            openApplicationDetails(appId);
        }
    } catch (err) {
        console.error("Failed to submit application:", err);
    }
}

// Event Listeners Setup
function setupEventListeners() {
    // Drawer Tab switching
    document.querySelectorAll(".drawer-tabs .tab-item").forEach(tab => {
        tab.addEventListener("click", () => {
            document.querySelectorAll(".drawer-tabs .tab-item").forEach(t => t.classList.remove("active"));
            tab.classList.add("active");
            
            const tabName = tab.getAttribute("data-tab");
            document.querySelectorAll(".drawer-body .tab-pane").forEach(pane => pane.classList.remove("active"));
            document.getElementById(`tab-${tabName}`).classList.add("active");
        });
    });

    // Close Drawer
    document.getElementById("drawer-close").addEventListener("click", closeDrawer);

    // History filter chips
    document.querySelectorAll(".history-filters .filter-chip").forEach(chip => {
        chip.addEventListener("click", () => {
            document.querySelectorAll(".history-filters .filter-chip").forEach(c => c.classList.remove("active"));
            chip.classList.add("active");
            renderApplications(chip.getAttribute("data-status"));
        });
    });

    // File Drag & Drop
    const dropZone = document.getElementById("file-drop-zone");
    const resumeInput = document.getElementById("resume-input");
    const uploadStatus = document.getElementById("upload-status");

    if (dropZone && resumeInput) {
        dropZone.addEventListener("click", () => resumeInput.click());
        
        dropZone.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropZone.classList.add("dragover");
        });
        
        dropZone.addEventListener("dragleave", () => {
            dropZone.classList.remove("dragover");
        });
        
        dropZone.addEventListener("drop", (e) => {
            e.preventDefault();
            dropZone.classList.remove("dragover");
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                handleResumeUpload(files[0]);
            }
        });

        resumeInput.addEventListener("change", (e) => {
            if (e.target.files.length > 0) {
                handleResumeUpload(e.target.files[0]);
            }
        });
    }

    // Handle Resume Upload
    async function handleResumeUpload(file) {
        if (!file.name.toLowerCase().endsWith(".pdf")) {
            showUploadStatus("Only PDF resumes are supported.", "error");
            return;
        }

        showUploadStatus("Uploading and parsing resume PDF with LLM (extracting facts)...", "loading");
        
        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("/api/profile/upload-resume", {
                method: "POST",
                body: formData
            });
            
            if (response.ok) {
                showUploadStatus("Resume parsed successfully! Truth layer synchronized.", "success");
                loadProfile(); // Reload profile details & facts
            } else {
                const err = await response.json();
                showUploadStatus(`Parsing failed: ${err.detail || "Server error"}`, "error");
            }
        } catch (err) {
            showUploadStatus(`Failed to connect to backend: ${err.message}`, "error");
        }
    }

    function showUploadStatus(msg, type) {
        if (!uploadStatus) return;
        uploadStatus.textContent = msg;
        uploadStatus.className = `status-msg ${type}`;
        
        if (type === "loading") {
            uploadStatus.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${msg}`;
        }
    }

    // Add Facts Modal
    const btnAddFact = document.getElementById("btn-add-fact");
    const modalAddFact = document.getElementById("add-fact-modal");
    const modalAddFactClose = document.getElementById("add-fact-close");
    const addFactForm = document.getElementById("add-fact-form");

    if (btnAddFact && modalAddFact) {
        btnAddFact.addEventListener("click", () => modalAddFact.classList.remove("hidden"));
        modalAddFactClose.addEventListener("click", () => modalAddFact.classList.add("hidden"));
        
        addFactForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const category = document.getElementById("fact-category").value;
            const fact = document.getElementById("fact-text").value;
            const source = document.getElementById("fact-source").value;

            try {
                const response = await fetch("/api/profile/facts", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ category, fact, source })
                });

                if (response.ok) {
                    modalAddFact.classList.add("hidden");
                    addFactForm.reset();
                    loadProfile(); // Reload
                } else {
                    const err = await response.json();
                    alert(`Failed to add fact: ${err.detail}`);
                }
            } catch (err) {
                alert(`Error: ${err.message}`);
            }
        });
    }

    // Job Matcher Submit
    const matcherForm = document.getElementById("job-matcher-form");
    if (matcherForm) {
        matcherForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            
            const jobUrl = document.getElementById("job-url").value.trim();
            const manualText = document.getElementById("job-text").value.trim();
            
            if (!jobUrl && !manualText) {
                alert("Please provide either a Job URL or paste the Job Description text.");
                return;
            }

            const btnSubmit = document.getElementById("btn-start-matcher");
            const originalBtnHTML = btnSubmit.innerHTML;
            btnSubmit.disabled = true;
            btnSubmit.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> Enqueuing Task...`;

            try {
                const response = await fetch("/api/apply", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ job_url: jobUrl || null, manual_text: manualText || null })
                });

                if (response.ok) {
                    const res = await response.json();
                    matcherForm.reset();
                    // Go to dashboard to watch progress
                    navigateToPage("dashboard");
                    // Reload list
                    loadApplications();
                } else {
                    const err = await response.json();
                    alert(`Failed to start matching: ${err.detail}`);
                }
            } catch (err) {
                alert(`Network error: ${err.message}`);
            } finally {
                btnSubmit.disabled = false;
                btnSubmit.innerHTML = originalBtnHTML;
            }
        });
    }

    // Clipboard Copy Buttons
    const btnCopyResume = document.getElementById("btn-copy-resume");
    const btnCopyCover = document.getElementById("btn-copy-cover");

    if (btnCopyResume) {
        btnCopyResume.addEventListener("click", () => {
            const text = document.getElementById("preview-resume-text").textContent;
            navigator.clipboard.writeText(text);
            btnCopyResume.innerHTML = `<i class="fa-solid fa-check"></i> Copied!`;
            setTimeout(() => btnCopyResume.innerHTML = `<i class="fa-solid fa-copy"></i> Copy`, 2000);
        });
    }

    if (btnCopyCover) {
        btnCopyCover.addEventListener("click", () => {
            const text = document.getElementById("preview-cover-text").textContent;
            navigator.clipboard.writeText(text);
            btnCopyCover.innerHTML = `<i class="fa-solid fa-check"></i> Copied!`;
            setTimeout(() => btnCopyCover.innerHTML = `<i class="fa-solid fa-copy"></i> Copy`, 2000);
        });
    }

}

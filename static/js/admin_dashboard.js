// =====================================================
// EduSummerizer Admin Dashboard JavaScript
// static/js/admin_dashboard.js
// =====================================================

"use strict";

const API = "/api/admin";

// Global caches
let studentsCache = [];
let facultyCache = [];
let materialsCache = [];
let summariesCache = [];
let quizzesCache = [];
let performanceCache = [];
let activityCache = [];

// =====================================================
// DOM READY
// =====================================================

document.addEventListener("DOMContentLoaded", () => {
    startClock();
    initializeSidebar();
    loadAdminProfile();
    loadDashboardSummary();
    loadStudents();
    loadFaculty();
    loadLoginMonitoring();
    loadMaterials();
    loadColleges();
    loadSummaries();
    loadQuizzes();
    loadPerformance();
    loadActivity();
    loadReports();
});

// =====================================================
// SIDEBAR NAVIGATION
// =====================================================

function initializeSidebar() {
    const items = document.querySelectorAll(".sidebar .menu li");

    items.forEach(item => {
        item.addEventListener("click", function () {
            const section = this.dataset.section;
            items.forEach(i => i.classList.remove("active"));
            this.classList.add("active");
            showSection(section);
        });
    });
}

function showSection(name) {
    document.querySelectorAll(".section").forEach(sec => {
        sec.classList.remove("active");
    });

    const target = document.getElementById(name + "Section");
    if (target) {
        target.classList.add("active");
        window.scrollTo({ top: 0, behavior: "smooth" });
    }
}

window.goToSection = function (name) {
    document.querySelectorAll(".sidebar .menu li").forEach(i => {
        i.classList.toggle("active", i.dataset.section === name);
    });
    showSection(name);
};

// =====================================================
// LIVE CLOCK
// =====================================================

function startClock() {
    const clock = document.getElementById("liveClock");
    if (!clock) return;
    setInterval(() => {
        clock.innerHTML = new Date().toLocaleTimeString();
    }, 1000);
}

// =====================================================
// PROFILE
// =====================================================

async function loadAdminProfile() {
    try {
        const response = await fetch(API + "/profile", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const profile = data.profile;
            const title = document.getElementById("welcomeTitle");
            if (title) title.textContent = `Welcome ${profile.name} 🛡️`;

            document.getElementById("profileName").textContent = profile.name;
            document.getElementById("profileEmail").textContent = profile.email;
            document.getElementById("profileRole").textContent = profile.role;
            document.getElementById("profileJoined").textContent = "Joined: " + (profile.joined || "-");
        }
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// DASHBOARD SUMMARY
// =====================================================

async function loadDashboardSummary() {
    try {
        const response = await fetch(API + "/dashboard", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const s = data.statistics;
            setText("statStudents", s.students);
            setText("statFaculty", s.faculty);
            setText("statSummaries", s.summaries);
            setText("statQuizzes", s.quizzes);
            setText("statActive", s.active_users);
            setText("statAvgProgress", s.average_progress + "%");
            setText("statMaterials", s.uploads);
            setText("statNotes", s.notes);
        }
    } catch (e) {
        console.error(e);
    }
}

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value || 0;
}

// =====================================================
// STUDENTS
// =====================================================

async function loadStudents() {
    try {
        const response = await fetch(API + "/students", { credentials: "include" });
        const data = await response.json();
        studentsCache = data.students || [];
        populateAccountCollegeFilter("studentCollegeFilter", studentsCache);
        renderStudents(studentsCache);
    } catch (e) {
        console.error(e);
    }
}

function renderStudents(students) {
    const body = document.getElementById("studentsBody");
    if (!body) return;

    const collegeFilter = document.getElementById("studentCollegeFilter");
    const search = (document.getElementById("studentSearch")?.value || "").trim().toLowerCase();
    const college = collegeFilter ? collegeFilter.value : "all";
    const filtered = students.filter(s =>
        (college === "all" || s.college === college) &&
        (!search || [s.name, s.email, s.mobile, s.roll_number, s.department, s.college]
            .some(value => String(value || "").toLowerCase().includes(search)))
    );

    if (!filtered.length) {
        body.innerHTML = '<tr><td colspan="14">No students found.</td></tr>';
        return;
    }

    const groups = filtered.reduce((result, student) => {
        const key = student.college || "College not provided";
        result[key] = result[key] || [];
        result[key].push(student);
        return result;
    }, {});

    body.innerHTML = Object.entries(groups).sort(([a], [b]) => a.localeCompare(b))
        .map(([collegeName, groupedStudents]) => `
            <tr class="group-header-row"><td colspan="14"><strong>${escapeHtml(collegeName)}</strong></td></tr>
            ${groupedStudents.map(s => `
                <tr>
                    <td>${escapeHtml(s.name)}</td>
                    <td>${escapeHtml(s.email)}</td>
                    <td>${escapeHtml(s.mobile)}</td>
                    <td>${escapeHtml(s.roll_number)}</td>
                    <td>${escapeHtml(s.college)}</td>
                    <td>${escapeHtml(s.department)}</td>
                    <td>${escapeHtml(s.degree)}</td>
                    <td>${escapeHtml(s.year)}</td>
                    <td>${escapeHtml(s.semester)}</td>
                    <td>${escapeHtml(s.section)}</td>
                    <td>${s.progress || 0}%</td>
                    <td>${s.score || 0}</td>
                    <td>${escapeHtml(s.joined)}</td>
                    <td>
                        <button class="small-btn ${s.status === "blocked" ? "success-btn" : "danger-btn"}" onclick="toggleStudentBlock(${s.id}, '${s.status}')" title="${s.status === "blocked" ? "Unblock student" : "Block student"}"><i class="fa-solid fa-user-${s.status === "blocked" ? "check" : "lock"}"></i></button>
                        <button class="danger-btn" onclick="deleteUser(${s.id})" title="Delete student"><i class="fa-solid fa-trash"></i></button>
                    </td>
                </tr>
            `).join("")}
        `).join("");
}

function populateAccountCollegeFilter(id, records) {
    const select = document.getElementById(id);
    if (!select) return;
    const selected = select.value || "all";
    const colleges = [...new Set(records.map(record => record.college).filter(Boolean))]
        .sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
    select.replaceChildren(new Option("All Colleges", "all"));
    colleges.forEach(college => select.add(new Option(college, college)));
    select.value = colleges.includes(selected) ? selected : "all";
}

function escapeHtml(value) {
    return String(value || "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

const studentSearchInput = document.getElementById("studentSearch");
const studentCollegeFilter = document.getElementById("studentCollegeFilter");
if (studentSearchInput) {
    studentSearchInput.addEventListener("input", () => renderStudents(studentsCache));
}
if (studentCollegeFilter) {
    studentCollegeFilter.addEventListener("change", () => renderStudents(studentsCache));
}

// =====================================================
// FACULTY
// =====================================================

async function loadFaculty() {
    try {
        const response = await fetch(API + "/faculty", { credentials: "include" });
        const data = await response.json();
        facultyCache = data.faculty || [];
        populateAccountCollegeFilter("facultyCollegeFilter", facultyCache);
        renderFaculty(facultyCache);
    } catch (e) {
        console.error(e);
    }
}

function renderFaculty(faculty) {
    const body = document.getElementById("facultyBody");
    if (!body) return;

    const collegeFilter = document.getElementById("facultyCollegeFilter");
    const search = (document.getElementById("facultySearch")?.value || "").trim().toLowerCase();
    const college = collegeFilter ? collegeFilter.value : "all";
    const filtered = faculty.filter(f =>
        (college === "all" || f.college === college) &&
        (!search || [f.name, f.email, f.mobile, f.department, f.designation, f.specialization, f.college]
            .some(value => String(value || "").toLowerCase().includes(search)))
    );

    if (!filtered.length) {
        body.innerHTML = '<tr><td colspan="10">No faculty found.</td></tr>';
        return;
    }

    const groups = filtered.reduce((result, member) => {
        const key = member.college || "College not provided";
        result[key] = result[key] || [];
        result[key].push(member);
        return result;
    }, {});

    body.innerHTML = Object.entries(groups).sort(([a], [b]) => a.localeCompare(b))
        .map(([collegeName, groupedFaculty]) => `
            <tr class="group-header-row"><td colspan="10"><strong>${escapeHtml(collegeName)}</strong></td></tr>
            ${groupedFaculty.map(f => `
                <tr>
                    <td>${escapeHtml(f.name)}</td>
                    <td>${escapeHtml(f.email)}</td>
                    <td>${escapeHtml(f.mobile)}</td>
                    <td>${escapeHtml(f.college)}</td>
                    <td>${escapeHtml(f.employee_id)}</td>
                    <td>${escapeHtml(f.department)}</td>
                    <td>${escapeHtml(f.designation)}</td>
                    <td>${escapeHtml(f.specialization)}</td>
                    <td>${escapeHtml(f.joined)}</td>
                    <td>
                        <button class="small-btn ${f.status === "blocked" ? "success-btn" : "danger-btn"}" onclick="toggleFacultyBlock(${f.id}, '${f.status}')" title="${f.status === "blocked" ? "Unblock faculty" : "Block faculty"}"><i class="fa-solid fa-user-${f.status === "blocked" ? "check" : "lock"}"></i></button>
                        <button class="danger-btn" onclick="deleteUser(${f.id})" title="Delete faculty"><i class="fa-solid fa-trash"></i></button>
                    </td>
                </tr>
            `).join("")}
        `).join("");
}

const facultySearchInput = document.getElementById("facultySearch");
const facultyCollegeFilter = document.getElementById("facultyCollegeFilter");
if (facultySearchInput) {
    facultySearchInput.addEventListener("input", () => renderFaculty(facultyCache));
}
if (facultyCollegeFilter) {
    facultyCollegeFilter.addEventListener("change", () => renderFaculty(facultyCache));
}

async function loadLoginMonitoring() {
    try {
        const response = await fetch(API + "/login-monitoring", { credentials: "include" });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || "Could not load login monitoring");

        const simpleRow = account => `<tr><td>${account.name}</td><td>${account.email}</td><td>${account.status}</td><td>${account.last_login_at ? formatDateTime(account.last_login_at) : "Never"}</td></tr>`;
        const blockedRow = account => `<tr><td>${account.name}</td><td>${account.email}</td><td>${account.status}</td><td>${account.failed_attempts}</td><td><button class="small-btn" onclick="${account.role === "student" ? "unblockStudent" : "unblockFaculty"}(${account.id})">Approve / Unblock</button></td></tr>`;
        document.getElementById("studentLoginsBody").innerHTML = (data.students || []).map(simpleRow).join("") || '<tr><td colspan="4">No students found.</td></tr>';
        document.getElementById("facultyLoginsBody").innerHTML = (data.faculty || []).map(simpleRow).join("") || '<tr><td colspan="4">No faculty found.</td></tr>';
        document.getElementById("blockedStudentBody").innerHTML = (data.blocked_students || []).map(blockedRow).join("") || '<tr><td colspan="5">No blocked students.</td></tr>';
        document.getElementById("blockedFacultyBody").innerHTML = (data.blocked_faculty || []).map(blockedRow).join("") || '<tr><td colspan="5">No blocked faculty.</td></tr>';
    } catch (error) {
        console.error(error);
        ["studentLoginsBody", "facultyLoginsBody", "blockedStudentBody", "blockedFacultyBody"].forEach(id => {
            const body = document.getElementById(id);
            if (body) body.innerHTML = '<tr><td colspan="5">Unable to load account details.</td></tr>';
        });
    }
}

window.unblockStudent = async function (studentId) {
    try {
        const response = await fetch(API + `/student/${studentId}/unblock`, { method: "POST", credentials: "include" });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || "Could not unblock student");
        showToast("Student account approved", "success");
        loadLoginMonitoring();
    } catch (error) {
        showToast(error.message, "error");
    }
};

window.unblockFaculty = async function (facultyId) {
    try {
        const response = await fetch(API + `/faculty/${facultyId}/unblock`, { method: "POST", credentials: "include" });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || "Could not unblock faculty");
        showToast("Faculty account approved", "success");
        loadLoginMonitoring();
    } catch (error) {
        showToast(error.message, "error");
    }
};

async function changeAccountBlock(role, userId, isBlocked) {
    const action = isBlocked ? "unblock" : "block";
    try {
        const response = await fetch(API + `/${role}/${userId}/${action}`, { method: "POST", credentials: "include" });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || `Could not ${action} account`);
        showToast(data.message, "success");
        if (role === "student") loadStudents();
        else loadFaculty();
        loadLoginMonitoring();
    } catch (error) {
        showToast(error.message, "error");
    }
}

window.toggleStudentBlock = function (studentId, status) {
    changeAccountBlock("student", studentId, status === "blocked");
};

window.toggleFacultyBlock = function (facultyId, status) {
    changeAccountBlock("faculty", facultyId, status === "blocked");
};

// =====================================================
// MATERIALS
// =====================================================

async function loadMaterials() {
    try {
        const response = await fetch(API + "/materials", { credentials: "include" });
        const data = await response.json();
        materialsCache = data.materials || [];

        const body = document.getElementById("materialsBody");
        if (!body) return;

        if (!materialsCache.length) {
            body.innerHTML = '<tr><td colspan="6">No materials uploaded.</td></tr>';
            return;
        }

        body.innerHTML = materialsCache.map(m => `
            <tr>
                <td>${m.filename}</td>
                <td>${m.type}</td>
                <td>${formatSize(m.size)}</td>
                <td>${m.source}</td>
                <td>${m.college || "-"}</td>
                <td>${formatDateTime(m.created_at)}</td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

async function loadColleges() {
    try {
        const response = await fetch(API + "/colleges", { credentials: "include" });
        const data = await response.json();
        const select = document.getElementById("adminMaterialCollege");
        if (!select || !data.success) return;
        select.innerHTML = '<option value="">Select registered college</option>';
        (data.colleges || []).forEach(college => {
            const option = document.createElement("option");
            option.value = college;
            option.textContent = college;
            select.appendChild(option);
        });
    } catch (error) {
        console.error(error);
    }
}

const adminMaterialUpload = document.getElementById("adminMaterialUpload");
if (adminMaterialUpload) {
    adminMaterialUpload.addEventListener("click", async () => {
        const file = document.getElementById("adminMaterialFile").files[0];
        const college = document.getElementById("adminMaterialCollege").value;
        if (!file || !college) {
            showToast("Select a college and file first", "warning");
            return;
        }
        const formData = new FormData();
        formData.append("file", file);
        formData.append("college", college);
        formData.append("category", document.getElementById("adminMaterialCategory").value || "admin material");
        try {
            const response = await fetch(API + "/materials/upload", { method: "POST", credentials: "include", body: formData });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "Upload failed");
            showToast("Material shared successfully", "success");
            document.getElementById("adminMaterialFile").value = "";
            loadMaterials();
            loadDashboardSummary();
        } catch (error) {
            showToast(error.message, "error");
        }
    });
}

// =====================================================
// SUMMARIES
// =====================================================

async function loadSummaries() {
    try {
        const response = await fetch(API + "/summaries", { credentials: "include" });
        const data = await response.json();
        summariesCache = data.summaries || [];

        const body = document.getElementById("summariesBody");
        if (!body) return;

        if (!summariesCache.length) {
            body.innerHTML = '<tr><td colspan="4">No summaries found.</td></tr>';
            return;
        }

        body.innerHTML = summariesCache.map(s => `
            <tr>
                <td>${s.title}</td>
                <td>${s.owner}</td>
                <td>${s.language}</td>
                <td>${formatDateTime(s.created_at)}</td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// QUIZZES
// =====================================================

async function loadQuizzes() {
    try {
        const response = await fetch(API + "/quizzes", { credentials: "include" });
        const data = await response.json();
        quizzesCache = data.quizzes || [];

        const body = document.getElementById("quizzesBody");
        if (!body) return;

        if (!quizzesCache.length) {
            body.innerHTML = '<tr><td colspan="4">No quizzes found.</td></tr>';
            return;
        }

        body.innerHTML = quizzesCache.map(q => `
            <tr>
                <td>${q.title}</td>
                <td>${q.description || "-"}</td>
                <td>${q.questions || 0}</td>
                <td>${formatDateTime(q.created_at)}</td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// PERFORMANCE
// =====================================================

async function loadPerformance() {
    try {
        const response = await fetch(API + "/performance", { credentials: "include" });
        const data = await response.json();
        performanceCache = data.performance || [];

        const body = document.getElementById("performanceBody");
        if (!body) return;

        if (!performanceCache.length) {
            body.innerHTML = '<tr><td colspan="5">No performance data.</td></tr>';
            return;
        }

        body.innerHTML = performanceCache.map(p => `
            <tr>
                <td>${p.name}</td>
                <td>${p.email}</td>
                <td>${p.progress || 0}%</td>
                <td>${p.score || 0}</td>
                <td>${p.completed_tasks || 0}/${p.total_tasks || 0}</td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// ACTIVITY
// =====================================================

async function loadActivity() {
    try {
        const response = await fetch(API + "/activity", { credentials: "include" });
        const data = await response.json();
        activityCache = data.activity || [];

        const body = document.getElementById("activityBody");
        if (!body) return;

        if (!activityCache.length) {
            body.innerHTML = '<tr><td colspan="4">No activity recorded.</td></tr>';
            return;
        }

        body.innerHTML = activityCache.map(a => `
            <tr>
                <td>${a.student}</td>
                <td>${a.activity_type || "-"}</td>
                <td>${a.detail || "-"}</td>
                <td>${formatDateTime(a.created_at)}</td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// REPORTS
// =====================================================

async function loadReports() {
    try {
        const response = await fetch(API + "/reports", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const r = data.report;
            setText("repStudents", r.students);
            setText("repFaculty", r.faculty);
            setText("repUploads", r.uploads);
            setText("repNotes", r.notes);
            setText("repSummaries", r.summaries);
            setText("repQuizzes", r.quizzes);
            setText("repAttendance", r.attendance);
            setText("repActivity", r.activity);
        }
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// DELETE USER
// =====================================================

window.deleteUser = async function (id) {
    if (!confirm("Delete this user and all their data?")) return;
    try {
        const response = await fetch(API + "/user/" + id, { method: "DELETE", credentials: "include" });
        const data = await response.json();
        if (data.success) {
            showToast(data.message, "success");
            loadStudents();
            loadFaculty();
            loadDashboardSummary();
            loadPerformance();
            loadMaterials();
            loadSummaries();
            loadQuizzes();
            loadActivity();
            loadReports();
            loadLoginMonitoring();
        } else {
            showToast(data.message || "Failed to delete", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Server error", "error");
    }
};

// =====================================================
// UTILITIES
// =====================================================

function formatDateTime(iso) {
    if (!iso) return "-";
    try {
        const d = new Date(iso);
        return d.toLocaleDateString() + " " + d.toLocaleTimeString();
    } catch {
        return iso;
    }
}

function formatSize(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    let size = bytes;
    while (size >= 1024 && i < units.length - 1) {
        size /= 1024;
        i++;
    }
    return size.toFixed(1) + " " + units[i];
}

function showToast(message, type = "success") {
    let toast = document.createElement("div");
    toast.className = "toast " + type;
    toast.innerHTML = message;
    toast.style.cssText = `
        position: fixed; bottom: 20px; right: 20px; z-index: 9999;
        padding: 12px 20px; border-radius: 8px; color: #fff;
        font-weight: 500; box-shadow: 0 4px 12px rgba(0,0,0,.2);
        animation: slideIn .3s ease;
    `;
    if (type === "success") toast.style.background = "#22c55e";
    else if (type === "error") toast.style.background = "#ef4444";
    else if (type === "warning") toast.style.background = "#f59e0b";
    else toast.style.background = "#3b82f6";

    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

// =====================================================
// END OF admin_dashboard.js
// =====================================================

// =====================================================
// EduSummerizer Faculty Management Dashboard
// static/js/faculty_dashboard.js
// =====================================================

"use strict";

const API = "/api/faculty";

// Global caches
let studentsCache = [];
let groupedStudentsCache = {};
let groupedCollegesCache = {};
let currentDepartmentFilter = "all";
let currentCollegeFilter = "all";
let facultyCollege = "";
let attendanceCache = [];
let activityCache = [];
let credentialsCache = [];
let syllabusCache = [];
let materialsCache = [];
let studentPerformanceChart;
let studentActivityChart;

// =====================================================
// DOM READY
// =====================================================

document.addEventListener("DOMContentLoaded", () => {
    startClock();
    initializeSidebar();
    loadFacultyProfile();
    loadDashboardSummary();
    loadStudents();
    loadCredentials();
    loadAttendance();
    loadActivity();
    loadSyllabus();
    loadMaterials();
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

// Expose for quick action buttons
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

async function loadFacultyProfile() {
    try {
        const response = await fetch(API + "/profile", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const profile = data.profile;
            const title = document.getElementById("welcomeTitle");
            if (title) title.textContent = `Welcome ${profile.name} 👨‍🏫`;

            document.getElementById("profileName").textContent = profile.name;
            document.getElementById("profileEmail").textContent = profile.email;
            document.getElementById("profileRole").textContent = profile.designation || "Faculty";
            document.getElementById("profileDept").textContent = profile.department || "";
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
        const response = await fetch(API + "/manage-summary", { credentials: "include" });
        const data = await response.json();
        if (data.success) {
            const s = data.summary;
            setText("statStudents", s.students);
            setText("statAttendance", s.attendance_records);
            setText("statActivity", s.activity_records);
            setText("statSyllabus", s.syllabus_items);
            setText("statMaterials", s.materials);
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
        groupedStudentsCache = data.grouped_students || {};
        groupedCollegesCache = data.grouped_colleges || {};
        facultyCollege = data.college || "";
        const collegeLabel = document.getElementById("facultyCollege");
        if (collegeLabel) collegeLabel.textContent = facultyCollege || "College not configured";

        populateCollegeFilter(groupedCollegesCache);
        populateDepartmentFilter(groupedStudentsCache);
        renderStudents(studentsCache, groupedStudentsCache, currentDepartmentFilter);
        populateStudentSelects();
        renderAttendance(attendanceCache);
    } catch (e) {
        console.error(e);
    }
}

function populateCollegeFilter(groupedColleges = {}) {
    const filter = document.getElementById("collegeFilter");
    if (!filter) return;

    const colleges = Object.keys(groupedColleges).sort((a, b) =>
        a.localeCompare(b, undefined, { sensitivity: "base" })
    );
    filter.innerHTML = '<option value="all">All Colleges</option>' +
        colleges.map(college => `<option value="${college}">${college}</option>`).join("");
    filter.value = colleges.includes(currentCollegeFilter) ? currentCollegeFilter : "all";
    filter.onchange = () => {
        currentCollegeFilter = filter.value;
        const selectedStudents = currentCollegeFilter === "all"
            ? studentsCache
            : (groupedCollegesCache[currentCollegeFilter] || []);
        const selectedGroups = groupStudentsByDepartment(selectedStudents);
        populateDepartmentFilter(selectedGroups);
        renderStudents(selectedStudents, selectedGroups, "all");
    };
}

function groupStudentsByDepartment(students) {
    return students.reduce((groups, student) => {
        const department = (student.department || "Uncategorized").trim();
        groups[department] = groups[department] || [];
        groups[department].push(student);
        return groups;
    }, {});
}

function populateDepartmentFilter(groupedStudents = {}) {
    const filter = document.getElementById("departmentFilter");
    if (!filter) return;

    const departments = Object.keys(groupedStudents || {}).sort((a, b) =>
        a.localeCompare(b, undefined, { sensitivity: "base" })
    );
    filter.innerHTML = '<option value="all">All Departments</option>' +
        departments.map(dept => `<option value="${dept}">${dept}</option>`).join("");
    filter.value = currentDepartmentFilter in groupedStudents || currentDepartmentFilter === "all"
        ? currentDepartmentFilter
        : "all";

    filter.onchange = () => {
        currentDepartmentFilter = filter.value;
        const selectedStudents = currentCollegeFilter === "all"
            ? studentsCache
            : (groupedCollegesCache[currentCollegeFilter] || []);
        renderStudents(selectedStudents, groupStudentsByDepartment(selectedStudents), currentDepartmentFilter);
    };
}

function renderStudents(students, groupedStudents = {}, departmentFilter = "all") {
    const body = document.getElementById("studentsBody");
    if (!body) return;

    if (!students.length) {
        body.innerHTML = '<tr><td colspan="13">No students found.</td></tr>';
        return;
    }

    const filteredGroups = departmentFilter === "all"
        ? Object.entries(groupedStudents || {})
        : Object.entries(groupedStudents || {}).filter(([department]) => department === departmentFilter);

    if (filteredGroups.length) {
        body.innerHTML = filteredGroups.map(([department, items]) => {
            const rows = [...items].sort((a, b) =>
                (a.name || "").localeCompare(b.name || "", undefined, { sensitivity: "base" })
            ).map(s => `
                <tr>
                    <td>${escapeHtml(s.name)}</td>
                    <td>${escapeHtml(s.email)}</td>
                    <td>${escapeHtml(s.mobile)}</td>
                    <td>${escapeHtml(s.roll_number)}</td>
                    <td>${escapeHtml(s.department)}</td>
                    <td>${escapeHtml(s.degree)}</td>
                    <td>${escapeHtml(s.year)}</td>
                    <td>${escapeHtml(s.semester)}</td>
                    <td>${escapeHtml(s.section)}</td>
                    <td>${s.progress || 0}%</td>
                    <td>${s.score || 0}</td>
                    <td>${escapeHtml(s.joined)}</td>
                    <td>
                        <button class="small-btn" onclick="viewStudent(${s.id})">View</button>
                        <button class="small-btn danger" onclick="confirmDeleteStudent(${s.id})">Delete</button>
                    </td>
                </tr>
            `).join("");

            return `
                <tr class="group-header-row">
                    <td colspan="13"><strong>${escapeHtml(department)}</strong></td>
                </tr>
                ${rows}
            `;
        }).join("");
        return;
    }

    body.innerHTML = students.map(s => `
        <tr>
            <td>${escapeHtml(s.name)}</td>
            <td>${escapeHtml(s.email)}</td>
            <td>${escapeHtml(s.mobile)}</td>
            <td>${escapeHtml(s.roll_number)}</td>
            <td>${escapeHtml(s.department)}</td>
            <td>${escapeHtml(s.degree)}</td>
            <td>${escapeHtml(s.year)}</td>
            <td>${escapeHtml(s.semester)}</td>
            <td>${escapeHtml(s.section)}</td>
            <td>${s.progress || 0}%</td>
            <td>${s.score || 0}</td>
            <td>${escapeHtml(s.joined)}</td>
            <td>
                <button class="small-btn" onclick="viewStudent(${s.id})">View</button>
                <button class="small-btn danger" onclick="confirmDeleteStudent(${s.id})">Delete</button>
            </td>
        </tr>
    `).join("");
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

function viewStudent(id) {
    // Fetch student details and show a simple info dialog
    (async function () {
        try {
            const resp = await fetch(API + `/student/${id}`, { credentials: 'include' });
            const data = await resp.json();
            if (data.success && data.student) {
                const s = data.student;
                alert(`Student:\nName: ${s.name}\nEmail: ${s.email}\nMobile: ${s.mobile || '-'}\nCollege: ${s.college || '-'}\nRoll number: ${s.roll_number || '-'}\nDepartment: ${s.department || '-'}\nDegree: ${s.degree || '-'}\nYear: ${s.year || '-'}\nSemester: ${s.semester || '-'}\nSection: ${s.section || '-'}\nJoined: ${s.joined || '-'}\n`);
            } else {
                alert(data.message || 'Student not found');
            }
        } catch (e) {
            console.error(e);
            alert('Could not load student details');
        }
    })();
}

function confirmDeleteStudent(id) {
    if (!confirm("Delete this student? This cannot be undone.")) return;
    deleteStudent(id);
}

async function deleteStudent(id) {
    try {
        const resp = await fetch(API + `/student/${id}`, {
            method: 'DELETE',
            credentials: 'include'
        });
        const data = await resp.json();
        if (data.success) {
            showToast('Student deleted', 'success');
            loadStudents();
            loadDashboardSummary();
        } else {
            showToast(data.message || 'Delete failed', 'error');
        }
    } catch (e) {
        console.error(e);
        showToast('Server error', 'error');
    }
}

function populateStudentSelects() {
    const options = [...studentsCache].sort((a, b) =>
        (a.name || "").localeCompare(b.name || "", undefined, { sensitivity: "base" })
    ).map(s =>
        `<option value="${s.id}">${s.name}</option>`
    ).join("");

    ["attendanceStudent", "activityStudent"].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.innerHTML = options;
    });

    const activityStudent = document.getElementById("activityStudent");
    if (activityStudent) activityStudent.addEventListener("change", loadSelectedStudentCharts);
}

async function loadSelectedStudentCharts() {
    const studentId = document.getElementById("activityStudent")?.value;
    if (!studentId || typeof Chart === "undefined") return;

    try {
        const response = await fetch(API + `/student/${studentId}/activity-chart`, { credentials: "include" });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || "Could not load student activity");

        const status = document.getElementById("selectedStudentChartStatus");
        if (status) status.textContent = `${data.student.name} | Progress: ${data.performance.progress}% | Quiz score: ${data.performance.score}`;

        studentPerformanceChart?.destroy();
        studentPerformanceChart = new Chart(document.getElementById("studentPerformanceChart"), {
            type: "pie",
            data: { labels: ["Progress", "Quiz Score", "Completed Tasks"], datasets: [{ label: data.student.name, data: [data.performance.progress, data.performance.score, data.performance.tasks], backgroundColor: ["#2563eb", "#16a34a", "#f59e0b"] }] },
            options: { responsive: true, maintainAspectRatio: false }
        });

        const activityByDate = {};
        data.activity.forEach(item => {
            const date = new Date(item.created_at).toLocaleDateString();
            activityByDate[date] = (activityByDate[date] || 0) + 1;
        });
        studentActivityChart?.destroy();
        studentActivityChart = new Chart(document.getElementById("studentActivityChart"), {
            type: "bar",
            data: { labels: Object.keys(activityByDate), datasets: [{ label: "Activities by time", data: Object.values(activityByDate), backgroundColor: "#7c3aed" }] },
            options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }
        });
    } catch (error) {
        console.error(error);
        const status = document.getElementById("selectedStudentChartStatus");
        if (status) status.textContent = "Could not load this student's performance.";
    }
}

// Search students
const searchInput = document.getElementById("studentSearch");
if (searchInput) {
    searchInput.addEventListener("keyup", function () {
        const q = this.value.toLowerCase();
        const selectedStudents = studentsCache.filter(s =>
            (s.name || "").toLowerCase().includes(q) ||
            (s.email || "").toLowerCase().includes(q)
        );
        renderStudents(selectedStudents, groupStudentsByDepartment(selectedStudents), currentDepartmentFilter);
    });
}

// =====================================================
// ATTENDANCE
// =====================================================

async function markAttendance() {
    const student_id = document.getElementById("attendanceStudent").value;
    const status = document.getElementById("attendanceStatus").value;
    const date = document.getElementById("attendanceDate").value;
    const note = document.getElementById("attendanceNote").value;

    if (!student_id) {
        showToast("Please select a student", "warning");
        return;
    }

    const payload = { student_id: parseInt(student_id), status, note };
    if (date) payload.date = date;

    try {
        const response = await fetch(API + "/attendance/mark", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await response.json();

        if (data.success) {
            showToast("Attendance marked successfully", "success");
            document.getElementById("attendanceNote").value = "";
            document.getElementById("attendanceDate").value = "";
            loadAttendance();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to mark attendance", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Server error", "error");
    }
}

async function loadAttendance() {
    try {
        const filterDate = document.getElementById("attendanceFilterDate").value;
        let url = API + "/attendance";
        if (filterDate) url += "?date=" + filterDate;

        const response = await fetch(url, { credentials: "include" });
        const data = await response.json();
        attendanceCache = data.attendance || [];

        renderAttendance(attendanceCache);
    } catch (e) {
        console.error(e);
    }
}

function renderAttendance(records) {
    const body = document.getElementById("attendanceBody");
    if (!body) return;

    if (!records.length) {
        body.innerHTML = '<tr><td colspan="5">No attendance records.</td></tr>';
        return;
    }

    body.innerHTML = records.map(r => {
        const student = studentsCache.find(s => s.id == r.student_id);
        const statusClass = "status-" + r.status;
        return `
            <tr>
                <td>${student ? student.name : "Student #" + r.student_id}</td>
                <td>${r.date}</td>
                <td><span class="badge ${statusClass}">${r.status}</span></td>
                <td>${r.note || "-"}</td>
                <td><button class="danger-btn" onclick="deleteAttendance(${r.id})"><i class="fa-solid fa-trash"></i></button></td>
            </tr>
        `;
    }).join("");
}

window.deleteAttendance = async function (id) {
    if (!confirm("Delete this attendance record?")) return;
    try {
        const response = await fetch(API + "/attendance/" + id, { method: "DELETE", credentials: "include" });
        const data = await response.json();
        if (data.success) {
            showToast("Attendance record deleted", "success");
            loadAttendance();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to delete", "error");
        }
    } catch (e) {
        console.error(e);
    }
};

// =====================================================
// STUDENT ACTIVITY
// =====================================================

async function logActivity() {
    const student_id = document.getElementById("activityStudent").value;
    const activity_type = document.getElementById("activityType").value.trim();
    const detail = document.getElementById("activityDetail").value.trim();

    if (!student_id) {
        showToast("Please select a student", "warning");
        return;
    }

    const payload = { student_id: parseInt(student_id), activity_type, detail };

    try {
        const response = await fetch(API + "/activity", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await response.json();

        if (data.success) {
            showToast("Activity logged successfully", "success");
            document.getElementById("activityType").value = "";
            document.getElementById("activityDetail").value = "";
            loadActivity();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to log activity", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Server error", "error");
    }
}

async function loadActivity() {
    try {
        const response = await fetch(API + "/activity", { credentials: "include" });
        const data = await response.json();
        activityCache = data.activity || [];

        const body = document.getElementById("activityBody");
        if (!body) return;

        if (!activityCache.length) {
            body.innerHTML = '<tr><td colspan="4">No activity logged.</td></tr>';
            return;
        }

        body.innerHTML = activityCache.map(a => {
            const student = studentsCache.find(s => s.id === a.student_id);
            return `
                <tr>
                    <td>${student ? student.name : "Student #" + a.student_id}</td>
                    <td>${a.activity_type || "-"}</td>
                    <td>${a.detail || "-"}</td>
                    <td>${formatDateTime(a.created_at)}</td>
                </tr>
            `;
        }).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// CREDENTIALS
// =====================================================

async function loadCredentials() {
    try {
        const response = await fetch(API + "/credentials", { credentials: "include" });
        const data = await response.json();
        credentialsCache = data.credentials || [];

        const body = document.getElementById("credentialsBody");
        if (!body) return;

        if (!credentialsCache.length) {
            body.innerHTML = '<tr><td colspan="6">No students found.</td></tr>';
            return;
        }

        body.innerHTML = credentialsCache.map(c => `
            <tr>
                <td>${c.name}</td>
                <td>${c.email}</td>
                <td>${c.mobile || "-"}</td>
                <td>${c.role}</td>
                <td>${c.created_at}</td>
                <td>
                    <button class="small-btn" onclick="viewStudent(${c.id})">View</button>
                    <button class="small-btn danger" onclick="confirmDeleteStudent(${c.id}, '${String(c.name).replace(/'/g, "\\'")}')">Delete</button>
                </td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

// =====================================================
// SYLLABUS
// =====================================================

async function addSyllabus() {
    const subject = document.getElementById("syllabusSubject").value.trim();
    const unit = document.getElementById("syllabusUnit").value.trim();
    const topic = document.getElementById("syllabusTopic").value.trim();
    const description = document.getElementById("syllabusDescription").value.trim();

    if (!subject) {
        showToast("Subject is required", "warning");
        return;
    }

    const payload = { subject, unit, topic, description };

    try {
        const response = await fetch(API + "/syllabus", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await response.json();

        if (data.success) {
            showToast("Syllabus added successfully", "success");
            document.getElementById("syllabusSubject").value = "";
            document.getElementById("syllabusUnit").value = "";
            document.getElementById("syllabusTopic").value = "";
            document.getElementById("syllabusDescription").value = "";
            loadSyllabus();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to add syllabus", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Server error", "error");
    }
}

async function loadSyllabus() {
    try {
        const response = await fetch(API + "/syllabus", { credentials: "include" });
        const data = await response.json();
        syllabusCache = data.syllabus || [];

        const body = document.getElementById("syllabusBody");
        if (!body) return;

        if (!syllabusCache.length) {
            body.innerHTML = '<tr><td colspan="5">No syllabus items.</td></tr>';
            return;
        }

        body.innerHTML = syllabusCache.map(s => `
            <tr>
                <td>${s.subject}</td>
                <td>${s.unit || "-"}</td>
                <td>${s.topic || "-"}</td>
                <td>${s.description || "-"}</td>
                <td><button class="danger-btn" onclick="deleteSyllabus(${s.id})"><i class="fa-solid fa-trash"></i></button></td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

window.deleteSyllabus = async function (id) {
    if (!confirm("Delete this syllabus item?")) return;
    try {
        const response = await fetch(API + "/syllabus/" + id, { method: "DELETE", credentials: "include" });
        const data = await response.json();
        if (data.success) {
            showToast("Syllabus item deleted", "success");
            loadSyllabus();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to delete", "error");
        }
    } catch (e) {
        console.error(e);
    }
};

// =====================================================
// MATERIALS
// =====================================================

async function uploadMaterial() {
    const fileInput = document.getElementById("materialFile");
    const category = document.getElementById("materialCategory").value;

    if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
        showToast("Please select a file", "warning");
        return;
    }

    const formData = new FormData();
    formData.append("file", fileInput.files[0]);
    formData.append("category", category);

    try {
        const response = await fetch(API + "/materials/upload", {
            method: "POST",
            credentials: "include",
            body: formData
        });
        const data = await response.json();

        if (data.success) {
            showToast("Material uploaded successfully", "success");
            fileInput.value = "";
            loadMaterials();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Upload failed", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Server error", "error");
    }
}

async function loadMaterials() {
    try {
        const response = await fetch(API + "/materials", { credentials: "include" });
        const data = await response.json();
        materialsCache = data.materials || [];

        const body = document.getElementById("materialsBody");
        if (!body) return;

        if (!materialsCache.length) {
            body.innerHTML = '<tr><td colspan="5">No materials uploaded.</td></tr>';
            return;
        }

        body.innerHTML = materialsCache.map(m => `
            <tr>
                <td>${m.filename}</td>
                <td>${m.category || "material"}</td>
                <td>${formatSize(m.file_size)}</td>
                <td>${formatDateTime(m.created_at)}</td>
                <td><button class="danger-btn" onclick="deleteMaterial(${m.id})"><i class="fa-solid fa-trash"></i></button></td>
            </tr>
        `).join("");
    } catch (e) {
        console.error(e);
    }
}

window.deleteMaterial = async function (id) {
    if (!confirm("Delete this material?")) return;
    try {
        const response = await fetch(API + "/materials/" + id, { method: "DELETE", credentials: "include" });
        const data = await response.json();
        if (data.success) {
            showToast("Material deleted", "success");
            loadMaterials();
            loadDashboardSummary();
        } else {
            showToast(data.message || "Failed to delete", "error");
        }
    } catch (e) {
        console.error(e);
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
// END OF faculty_dashboard.js
// =====================================================
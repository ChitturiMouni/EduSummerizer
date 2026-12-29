(function () {
    const THEME_KEY = "edu_theme_mode";
    const SIDEBAR_KEY = "edu_sidebar_collapsed";
    const LEGACY_KEYS = [
        "student_dark",
        "faculty_dark",
        "admin_dark",
        "theme_mode"
    ];

    function readStoredTheme() {
        const saved = localStorage.getItem(THEME_KEY);
        if (saved === "dark" || saved === "light") {
            return saved;
        }

        for (const key of LEGACY_KEYS) {
            const value = localStorage.getItem(key);
            if (value === "true") return "dark";
            if (value === "false") return "light";
        }

        return "light";
    }

    function syncIcon(button, darkMode) {
        if (!button) return;

        const icon = button.querySelector("i");
        if (icon) {
            icon.classList.remove("fa-moon", "fa-sun");
            icon.classList.add(darkMode ? "fa-sun" : "fa-moon");
        }

        button.setAttribute("aria-label", darkMode ? "Switch to light mode" : "Switch to dark mode");
        button.title = darkMode ? "Switch to light mode" : "Switch to dark mode";
    }

    function applyTheme(mode) {
        const darkMode = mode === "dark";

        document.body.classList.remove("light", "dark", "dark-mode");
        document.body.classList.add(darkMode ? "dark" : "light");

        document.querySelectorAll("#darkMode").forEach((button) => {
            syncIcon(button, darkMode);
        });

        localStorage.setItem(THEME_KEY, darkMode ? "dark" : "light");
    }

    function toggleTheme() {
        const isDark = document.body.classList.contains("dark");
        applyTheme(isDark ? "light" : "dark");
    }

    function toggleSidebar() {
        const body = document.body;
        const sidebar = document.querySelector(".sidebar");
        const main = document.querySelector(".main, .main-content");
        const isMobile = window.innerWidth <= 992;
        const isOpen = isMobile
            ? sidebar && sidebar.classList.contains("open")
            : !body.classList.contains("sidebar-collapsed");
        const isCollapsed = isOpen;

        body.classList.toggle("sidebar-collapsed", isCollapsed);
        localStorage.setItem(SIDEBAR_KEY, String(isCollapsed));

        if (sidebar) {
            sidebar.classList.toggle("collapsed", isCollapsed);
            sidebar.classList.toggle("open", !isCollapsed && isMobile);
        }

        if (main) {
            main.classList.toggle("expanded", isCollapsed);
        }

        const toggleButtons = document.querySelectorAll(".hamburger-toggle, .menu-toggle");
        toggleButtons.forEach((button) => {
            const icon = button.querySelector("i");
            if (icon) {
                icon.classList.toggle("fa-bars", !isCollapsed);
                icon.classList.toggle("fa-arrow-right", isCollapsed);
            }
            button.setAttribute("aria-label", isCollapsed ? "Expand sidebar" : "Collapse sidebar");
        });
    }

    function restoreSidebarState() {
        if (window.innerWidth <= 992 || localStorage.getItem(SIDEBAR_KEY) !== "true") return;

        const sidebar = document.querySelector(".sidebar");
        const main = document.querySelector(".main, .main-content");
        document.body.classList.add("sidebar-collapsed");
        sidebar?.classList.add("collapsed");
        main?.classList.add("expanded");
        document.querySelectorAll(".hamburger-toggle, .menu-toggle").forEach((button) => {
            button.querySelector("i")?.classList.replace("fa-bars", "fa-arrow-right");
            button.setAttribute("aria-label", "Expand sidebar");
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        const initialMode = readStoredTheme();
        applyTheme(initialMode);

        document.querySelectorAll("#darkMode").forEach((button) => {
            button.addEventListener("click", toggleTheme);
        });

        const sidebarButtons = document.querySelectorAll(".hamburger-toggle, .menu-toggle");
        sidebarButtons.forEach((button) => {
            button.addEventListener("click", toggleSidebar);
        });

        restoreSidebarState();

        window.toggleSidebar = toggleSidebar;
    });

    window.EduTheme = { applyTheme, toggleTheme, readStoredTheme, toggleSidebar };
})();

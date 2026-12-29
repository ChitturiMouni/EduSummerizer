document.addEventListener("DOMContentLoaded", () => {
    const navbar = document.getElementById("navbar");
    const hamburger = document.getElementById("hamburger");
    const navLinks = document.getElementById("navLinks");
    const backToTop = document.getElementById("backToTop");

    function updateNavState() {
        const y = window.scrollY || window.pageYOffset;
        if (y > 70) {
            navbar.classList.add("scrolled");
        } else {
            navbar.classList.remove("scrolled");
        }

        if (y > 420) {
            backToTop.classList.add("show");
        } else {
            backToTop.classList.remove("show");
        }
    }

    window.addEventListener("scroll", updateNavState);
    updateNavState();

    hamburger && hamburger.addEventListener("click", () => {
        const isOpen = navLinks.classList.toggle("open");
        hamburger.setAttribute("aria-expanded", String(isOpen));
    });

    const navAnchors = document.querySelectorAll("a[href^='#']");
    navAnchors.forEach(anchor => {
        anchor.addEventListener("click", event => {
            event.preventDefault();
            const targetId = anchor.getAttribute("href");
            if (!targetId || targetId === "#") return;
            const section = document.querySelector(targetId);
            if (section) {
                const offset = navbar.offsetHeight;
                const top = section.getBoundingClientRect().top + window.scrollY - offset;
                window.scrollTo({ top, behavior: "smooth" });
            }

            if (navLinks) {
                navLinks.classList.remove("open");
            }
        });
    });

    const sections = Array.from(document.querySelectorAll("section[id]"));
    const navItems = Array.from(document.querySelectorAll(".nav-links a[href^='#']"));

    function highlightNav() {
        let current = "home";
        const scrollPosition = window.scrollY + 160;

        sections.forEach(section => {
            const sectionTop = section.offsetTop;
            const sectionHeight = section.offsetHeight;
            if (scrollPosition >= sectionTop && scrollPosition < sectionTop + sectionHeight) {
                current = section.getAttribute("id");
            }
        });

        navItems.forEach(item => {
            const linkTarget = item.getAttribute("href");
            if (linkTarget === `#${current}`) {
                item.classList.add("active");
            } else {
                item.classList.remove("active");
            }
        });
    }

    window.addEventListener("scroll", highlightNav);
    highlightNav();

    const revealEls = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window) {
        const observer = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add("visible");
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.18 });

        revealEls.forEach(el => observer.observe(el));
    } else {
        revealEls.forEach(el => el.classList.add("visible"));
    }

    const statNumbers = document.querySelectorAll(".stat-number");
    if (statNumbers.length) {
        const statObserver = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const el = entry.target;
                    const target = Number(el.getAttribute("data-count"));
                    const duration = 1400;
                    const startTime = performance.now();

                    function tick(now) {
                        const elapsed = now - startTime;
                        const progress = Math.min(elapsed / duration, 1);
                        const eased = 1 - Math.pow(1 - progress, 3);
                        el.textContent = Math.round(eased * target) + "+";

                        if (progress < 1) {
                            requestAnimationFrame(tick);
                        } else {
                            el.textContent = target + "+";
                        }
                    }
                    requestAnimationFrame(tick);
                    statObserver.unobserve(el);
                }
            });
        }, { rootMargin: "0px", threshold: 0.45 });

        statNumbers.forEach(number => statObserver.observe(number));
    }

    const backTopButton = document.getElementById("backToTop");
    if (backTopButton) {
        backTopButton.addEventListener("click", () => {
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
    }

    const contactForm = document.getElementById("contactForm");
    if (contactForm) {
        contactForm.addEventListener("submit", event => {
            event.preventDefault();
            const name = document.getElementById("cName").value.trim();
            const email = document.getElementById("cEmail").value.trim();
            const message = document.getElementById("cMessage").value.trim();

            if (!name || !email || !message) {
                showToast("Please fill all required contact details.", "error");
                return;
            }

            showToast("Thank you. We will get back soon.", "success");
            contactForm.reset();
        });
    }

    function showToast(message, type = "success") {
        const existing = document.querySelector(".toaster");
        if (existing) existing.remove();

        const toast = document.createElement("div");
        toast.className = "toaster show";
        toast.setAttribute("role", "status");
        toast.textContent = message;
        toast.style.background = type === "error" ? "#ba4444" : "#10213a";
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.classList.remove("show");
            setTimeout(() => toast.remove(), 300);
        }, 2800);
    }
});

(() => {
    if ("serviceWorker" in navigator) {
        window.addEventListener("load", () => {
            navigator.serviceWorker.register("/service-worker.js").catch((error) => {
                console.error("EduSummerizer service worker registration failed:", error);
            });
        });
    }

    const installButton = document.getElementById("installApp");
    const installStatus = document.getElementById("installStatus");
    if (!installButton || !installStatus) {
        return;
    }

    let installPrompt;
    const isIos = /iphone|ipad|ipod/i.test(window.navigator.userAgent)
        || (window.navigator.platform === "MacIntel" && window.navigator.maxTouchPoints > 1);
    const isStandalone = window.matchMedia("(display-mode: standalone)").matches
        || window.navigator.standalone === true;

    if (isStandalone) {
        installButton.hidden = true;
        installStatus.textContent = "EduSummerizer is already installed on this device.";
    } else if (isIos) {
        installButton.hidden = true;
        installStatus.textContent = "On iPhone or iPad, tap Share in Safari, then choose Add to Home Screen.";
    }

    window.addEventListener("beforeinstallprompt", (event) => {
        event.preventDefault();
        installPrompt = event;
        installButton.hidden = false;
        installStatus.textContent = "Ready to install. Tap the button to add EduSummerizer to your device.";
    });

    installButton.addEventListener("click", async () => {
        if (!installPrompt) {
            installStatus.textContent = "Open this page in Chrome or Edge and use the browser menu to install EduSummerizer. On iPhone or iPad, use Safari Share > Add to Home Screen.";
            return;
        }

        installButton.disabled = true;
        installPrompt.prompt();
        const choice = await installPrompt.userChoice;
        installPrompt = null;
        installButton.disabled = false;

        if (choice.outcome === "accepted") {
            installStatus.textContent = "EduSummerizer is being installed on your device.";
        } else {
            installStatus.textContent = "Installation was canceled. You can try again from your browser menu.";
        }
    });

    window.addEventListener("appinstalled", () => {
        installButton.hidden = true;
        installStatus.textContent = "EduSummerizer was installed successfully.";
    });
})();

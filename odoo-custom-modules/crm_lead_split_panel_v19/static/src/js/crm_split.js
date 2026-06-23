/** @odoo-module **/

const ROOT_SELECTOR = ".o_lead_opportunity_form .o_crm_lead_split_root";
const LEFT_MIN_WIDTH = 300;
const STORAGE_KEY = "crm_lead_split_left_width_px";

function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
}

function setLeftWidth(root, widthPx) {
    const max = Math.max(LEFT_MIN_WIDTH, root.clientWidth - LEFT_MIN_WIDTH);
    const clamped = clamp(widthPx, LEFT_MIN_WIDTH, max);
    root.style.setProperty("--crm-split-left-width", `${clamped}px`);
    try {
        window.localStorage.setItem(STORAGE_KEY, String(clamped));
    } catch {
        // Ignore storage errors in restricted browsers.
    }
}

function getInitialLeftWidth(root) {
    try {
        const stored = parseInt(window.localStorage.getItem(STORAGE_KEY), 10);
        if (!Number.isNaN(stored)) {
            return stored;
        }
    } catch {
        // Ignore storage errors in restricted browsers.
    }
    return Math.floor(root.clientWidth * 0.62);
}

function initSplitRoot(root) {
    if (root.dataset.crmSplitReady === "1") {
        return;
    }
    const handle = root.querySelector(".crm_split_handle");
    if (!handle) {
        return;
    }
    root.dataset.crmSplitReady = "1";
    setLeftWidth(root, getInitialLeftWidth(root));

    let dragging = false;
    let rootRect = null;

    const onPointerMove = (ev) => {
        if (!dragging || !rootRect) {
            return;
        }
        const newWidth = ev.clientX - rootRect.left;
        setLeftWidth(root, newWidth);
    };

    const stopDragging = () => {
        if (!dragging) {
            return;
        }
        dragging = false;
        document.body.classList.remove("o_crm_split_dragging");
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", stopDragging);
        window.removeEventListener("pointercancel", stopDragging);
    };

    handle.addEventListener("pointerdown", (ev) => {
        rootRect = root.getBoundingClientRect();
        dragging = true;
        document.body.classList.add("o_crm_split_dragging");
        handle.setPointerCapture?.(ev.pointerId);
        window.addEventListener("pointermove", onPointerMove);
        window.addEventListener("pointerup", stopDragging);
        window.addEventListener("pointercancel", stopDragging);
    });

    handle.addEventListener("keydown", (ev) => {
        if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") {
            return;
        }
        ev.preventDefault();
        const current = parseInt(
            getComputedStyle(root).getPropertyValue("--crm-split-left-width"),
            10
        ) || getInitialLeftWidth(root);
        const step = ev.shiftKey ? 40 : 20;
        setLeftWidth(root, current + (ev.key === "ArrowRight" ? step : -step));
    });

    const resizeObserver = new ResizeObserver(() => {
        const current = parseInt(
            getComputedStyle(root).getPropertyValue("--crm-split-left-width"),
            10
        ) || getInitialLeftWidth(root);
        setLeftWidth(root, current);
    });
    resizeObserver.observe(root);
}

function initAll() {
    document.querySelectorAll(ROOT_SELECTOR).forEach(initSplitRoot);
}

const domObserver = new MutationObserver(() => initAll());
domObserver.observe(document.documentElement, { childList: true, subtree: true });
initAll();


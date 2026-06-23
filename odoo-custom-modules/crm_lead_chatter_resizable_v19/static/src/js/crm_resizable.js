/** @odoo-module **/

const ROOT_FORM_SELECTOR = ".o_form_renderer.crm_resizable_layout, .o_form_view.crm_resizable_layout";
const MIN_LEFT_WIDTH     = 400;
const MIN_CHATTER_WIDTH  = 280;
const HANDLE_WIDTH       = 8;
const DEFAULT_CHATTER_WIDTH = 284;
const STORAGE_KEY_WIDTH  = "crm_chatter_left_width_px";
const STORAGE_KEY_LAYOUT = "crm_chatter_layout";

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

function getChatterElement(container) {
    return container.querySelector(
        ".o_ChatterContainer, .o-mail-Form-chatter, .o_FormRenderer_chatterContainer"
    );
}

function getResizableContainer(formEl) {
    const sheetBg = formEl.querySelector(".o_form_sheet_bg");
    if (!sheetBg?.parentElement) return null;
    const parent  = sheetBg.parentElement;
    const chatter = getChatterElement(parent);
    if (!chatter || chatter.parentElement !== parent) return null;
    return { parent, sheetBg, chatter };
}

function getSavedWidth() {
    try { const v = parseInt(localStorage.getItem(STORAGE_KEY_WIDTH), 10); return isNaN(v) ? null : v; }
    catch { return null; }
}
function getSavedLayout() {
    try { return localStorage.getItem(STORAGE_KEY_LAYOUT) || "right"; } catch { return "right"; }
}
function setSavedLayout(l) { try { localStorage.setItem(STORAGE_KEY_LAYOUT, l); } catch {} }

// pw = container pixel width (from ResizeObserver entry OR clientWidth for drag)
function computeSheetWidth(pw) {
    const saved = getSavedWidth();
    const desired = saved !== null
        ? saved
        : Math.max(MIN_LEFT_WIDTH, pw - DEFAULT_CHATTER_WIDTH - HANDLE_WIDTH);
    return clamp(desired, MIN_LEFT_WIDTH, Math.max(MIN_LEFT_WIDTH, pw - MIN_CHATTER_WIDTH - HANDLE_WIDTH));
}

function applySheetWidth(parent, sheetBg, pw, save = false) {
    if (!pw) return;
    const safe = computeSheetWidth(pw);
    sheetBg.style.flex  = `0 0 ${safe}px`;
    sheetBg.style.width = `${safe}px`;
    parent.style.setProperty("--crm-left-width", `${safe}px`);
    if (save) {
        try { localStorage.setItem(STORAGE_KEY_WIDTH, String(safe)); } catch {}
    }
}

function applyBottomStyles(parent, sheetBg, chatter, handle) {
    parent.style.setProperty("flex-direction", "column");
    parent.style.setProperty("flex-wrap",      "nowrap");
    parent.style.setProperty("height",         "auto");
    parent.style.setProperty("min-height",     "0");

    sheetBg.style.setProperty("flex",      "none",    "important");
    sheetBg.style.setProperty("width",     "100%",    "important");
    sheetBg.style.setProperty("max-width", "100%",    "important");
    sheetBg.style.setProperty("min-width", "0",       "important");
    sheetBg.style.setProperty("overflow",  "visible", "important");
    parent.style.removeProperty("--crm-left-width");

    chatter.style.setProperty("width",     "100%", "important");
    chatter.style.setProperty("min-width", "0",    "important");
    chatter.style.setProperty("max-width", "100%", "important");
    chatter.style.setProperty("flex",      "none", "important");

    handle.style.display = "none";
}

function applyRightChatterAndHandle(chatter, handle) {
    chatter.style.setProperty("flex",      "1 1 0",                  "important");
    chatter.style.setProperty("width",     "auto",                   "important");
    chatter.style.setProperty("min-width", `${MIN_CHATTER_WIDTH}px`, "important");
    chatter.style.removeProperty("max-width");
    handle.style.display = "";
}

function applyRightParent(parent, sheetBg) {
    parent.style.removeProperty("flex-direction");
    parent.style.removeProperty("flex-wrap");
    parent.style.removeProperty("height");
    parent.style.removeProperty("min-height");

    sheetBg.style.removeProperty("flex");
    sheetBg.style.removeProperty("width");
    sheetBg.style.removeProperty("max-width");
    sheetBg.style.removeProperty("min-width");
    sheetBg.style.removeProperty("overflow");
}

function applyLayout(state) {
    const { parent, sheetBg, chatter, handle, btn } = state;
    const isBottom = state.layout === "bottom";
    parent.classList.toggle("crm_chatter_bottom", isBottom);

    if (isBottom) {
        applyBottomStyles(parent, sheetBg, chatter, handle);
    } else {
        applyRightParent(parent, sheetBg);
        applyRightChatterAndHandle(chatter, handle);
        // Width is applied by the ResizeObserver using guaranteed contentRect.width
        const pw = parent.clientWidth;
        if (pw) applySheetWidth(parent, sheetBg, pw, false);
    }

    btn.title = isBottom ? "Chatter'ı sağa al" : "Chatter'ı aşağı al";
    btn.querySelector("i").className = isBottom ? "fa fa-columns" : "fa fa-level-down";
}

function initResizable(formEl) {
    const target = getResizableContainer(formEl);
    if (!target) return;
    const { parent, sheetBg, chatter } = target;
    if (parent.dataset.crmResizableReady === "1") return;
    parent.dataset.crmResizableReady = "1";
    parent.classList.add("crm_resizable_active");

    const handle = document.createElement("div");
    handle.className = "crm_resize_handle";
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    handle.setAttribute("tabindex", "0");
    parent.insertBefore(handle, chatter);

    const btn = document.createElement("button");
    btn.className = "crm_chatter_toggle_btn";
    btn.type = "button";
    btn.appendChild(document.createElement("i"));
    parent.appendChild(btn);

    const state = { parent, sheetBg, chatter, handle, btn, layout: getSavedLayout() };
    applyLayout(state);

    // ── Main ResizeObserver: uses contentRect.width (guaranteed accurate) ───
    // Fires on first observation AND on every container resize.
    new ResizeObserver((entries) => {
        if (state.layout !== "right") return;
        const pw = entries[0]?.contentRect?.width;
        if (pw > 0) applySheetWidth(parent, sheetBg, pw, false);
    }).observe(parent);

    // ── Re-apply when OWL restores o-aside on chatter after re-render ───────
    new MutationObserver(() => {
        if (state.layout !== "right") return;
        const pw = parent.clientWidth;
        if (pw) applySheetWidth(parent, sheetBg, pw, false);
    }).observe(chatter, { attributes: true, attributeFilter: ["class"] });

    // ── Toggle button ─────────────────────────────────────────────────────────
    btn.addEventListener("click", () => {
        state.layout = state.layout === "right" ? "bottom" : "right";
        setSavedLayout(state.layout);
        applyLayout(state);
        // After switching to right, ResizeObserver will fire and set correct width
    });

    // ── Drag to resize ────────────────────────────────────────────────────────
    let dragging = false, parentRect = null;
    const onPointerMove = (ev) => {
        if (!dragging || !parentRect) return;
        const pw = parentRect.width;
        const desired = ev.clientX - parentRect.left;
        const safe = clamp(desired, MIN_LEFT_WIDTH, Math.max(MIN_LEFT_WIDTH, pw - MIN_CHATTER_WIDTH - HANDLE_WIDTH));
        sheetBg.style.flex  = `0 0 ${safe}px`;
        sheetBg.style.width = `${safe}px`;
        parent.style.setProperty("--crm-left-width", `${safe}px`);
        try { localStorage.setItem(STORAGE_KEY_WIDTH, String(safe)); } catch {}
    };
    const stopDrag = () => {
        if (!dragging) return;
        dragging = false;
        document.body.classList.remove("crm_resizable_dragging");
        window.removeEventListener("pointermove",   onPointerMove);
        window.removeEventListener("pointerup",     stopDrag);
        window.removeEventListener("pointercancel", stopDrag);
    };
    handle.addEventListener("pointerdown", (ev) => {
        if (state.layout === "bottom") return;
        parentRect = parent.getBoundingClientRect();
        dragging   = true;
        document.body.classList.add("crm_resizable_dragging");
        handle.setPointerCapture?.(ev.pointerId);
        window.addEventListener("pointermove",   onPointerMove, { passive: true });
        window.addEventListener("pointerup",     stopDrag,      { once: true });
        window.addEventListener("pointercancel", stopDrag,      { once: true });
    });
    handle.addEventListener("keydown", (ev) => {
        if (state.layout === "bottom" || (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight")) return;
        ev.preventDefault();
        const pw  = parent.clientWidth;
        const cur = parseInt(parent.style.getPropertyValue("--crm-left-width"), 10) || computeSheetWidth(pw);
        const step = ev.shiftKey ? 48 : 24;
        const next = cur + (ev.key === "ArrowRight" ? step : -step);
        const safe = clamp(next, MIN_LEFT_WIDTH, Math.max(MIN_LEFT_WIDTH, pw - MIN_CHATTER_WIDTH - HANDLE_WIDTH));
        sheetBg.style.flex = `0 0 ${safe}px`;
        sheetBg.style.width = `${safe}px`;
        parent.style.setProperty("--crm-left-width", `${safe}px`);
        try { localStorage.setItem(STORAGE_KEY_WIDTH, String(safe)); } catch {}
    });
}

function initAll() {
    document.querySelectorAll(ROOT_FORM_SELECTOR).forEach(initResizable);
}

const domObserver = new MutationObserver(() => initAll());
domObserver.observe(document.documentElement, { childList: true, subtree: true });
initAll();

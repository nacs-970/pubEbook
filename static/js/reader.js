/**
 * reader.js — Reading progress tracking and reader chrome for pubEbook.
 *
 * Behaviors:
 *   D-10: Resume on page load — scroll to saved anchor or saved progress percentage.
 *   D-07: Section Intersection Observer — tracks the topmost visible section[id].
 *   D-08: Debounced scroll save — saves progress after 2s of no scrolling via sendBeacon.
 *   D-08: Tab close / navigate away — saves progress on visibilitychange + beforeunload.
 *   D-09: Auto-complete — fires POST /books/{slug}/complete when progress reaches 99%.
 *   D-06: Reader prefs apply on DOMContentLoaded via CSS custom properties.
 *   D-01: Auto-hide chrome bar — fades to opacity 0.15 after IDLE_MS of no interaction.
 *   D-04: TOC panel toggle — slide-in from right; only one panel open at a time.
 *   D-05: Settings panel toggle + immediate CSS custom property apply + fetch persist.
 *
 * Critical implementation notes:
 *   - Observes document.querySelectorAll("main section[id]") — NOT h2/h3 (SEH-02, Pitfall 1)
 *   - Uses navigator.sendBeacon with FormData — NOT fetch() in unload handlers (Pitfall 2)
 *   - SLUG read from document.body.dataset.slug (set by Jinja2 in reader.html, no leading /)
 */

"use strict";

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const SLUG = document.body.dataset.slug;           // e.g. "ebooks/jane-austen/pride-and-prejudice"
const PROGRESS_URL = `/books/${SLUG}/progress`;
const COMPLETE_URL = `/books/${SLUG}/complete`;
const DEBOUNCE_MS = 2000;  // 2s idle before saving progress (D-08)
const IDLE_MS = 2000;       // 2s idle before chrome bar fades (D-01)

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

let currentAnchorId = "";
let scrollTimer = null;
let completeSent = false;
let idleTimer = null;

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/**
 * Compute scroll progress as a fraction in [0.0, 1.0].
 * Returns 0 if the document is not scrollable.
 */
function getProgressPct() {
    const scrollable = document.documentElement.scrollHeight - window.innerHeight;
    return scrollable > 0 ? Math.min(1.0, window.scrollY / scrollable) : 0;
}

/**
 * Send progress save via sendBeacon (survives page unload).
 * FastAPI reads FormData as Form(...) parameters.
 */
function saveProgress() {
    const pct = getProgressPct();
    const fd = new FormData();
    fd.append("progress_pct", String(pct));
    fd.append("anchor_id", currentAnchorId || "");
    navigator.sendBeacon(PROGRESS_URL, fd);

    // Auto-complete at 99% to account for float imprecision (D-09)
    if (pct >= 0.99 && !completeSent) {
        completeSent = true;
        fetch(COMPLETE_URL, { method: "POST" });  // fire-and-forget; result discarded
    }
}

// ---------------------------------------------------------------------------
// 1. Resume on page load (D-10)
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// 5. Reader preferences CSS custom properties (D-06)
// ---------------------------------------------------------------------------

/**
 * PREF_CSS_MAP — maps body data-* attribute keys (camelCase) to CSS custom
 * property names and their value translation tables.
 */
const PREF_CSS_MAP = {
    fontFamily: {
        prop: "--reader-font-family",
        values: {
            serif: "Georgia, 'Palatino Linotype', serif",
            sans: "system-ui, -apple-system, 'Helvetica Neue', sans-serif",
        },
    },
    fontSize:    { prop: "--reader-font-size",    values: { small: "1rem", medium: "1.125rem", large: "1.25rem" } },
    columnWidth: { prop: "--reader-column-width", values: { narrow: "55ch", medium: "65ch", wide: "75ch" } },
    lineHeight:  { prop: "--reader-line-height",  values: { compact: "1.5", comfortable: "1.7", spacious: "2.0" } },
};

/**
 * Apply all reader preferences from body data-* attributes to CSS custom properties.
 * Called on DOMContentLoaded and whenever a preference changes.
 * @param {Object} [overrides] — optional {camelKey: rawValue} to override body dataset
 */
function applyReaderPrefs(overrides) {
    const ds = document.body.dataset;

    // Structural (non-map) preferences: dark mode toggles bg/fg/link
    const darkMode = (overrides && "darkMode" in overrides) ? overrides.darkMode : ds.darkMode;
    if (darkMode === "true") {
        document.documentElement.style.setProperty("--reader-bg", "#1A1916");
        document.documentElement.style.setProperty("--reader-fg", "#E8E4DE");
        document.documentElement.style.setProperty("--reader-link", "#7BAFD4");
    } else {
        document.documentElement.style.setProperty("--reader-bg", "#FAF7F2");
        document.documentElement.style.setProperty("--reader-fg", "#1A1916");
        document.documentElement.style.setProperty("--reader-link", "#1E3A5F");
    }

    // Map-based preferences
    for (const [key, def] of Object.entries(PREF_CSS_MAP)) {
        const rawValue = (overrides && key in overrides) ? overrides[key] : ds[key];
        const cssValue = def.values[rawValue];
        if (cssValue) {
            document.documentElement.style.setProperty(def.prop, cssValue);
        }
    }
}

// ---------------------------------------------------------------------------
// 1. Resume on page load (D-10) + apply prefs (D-06) + init progress %
// ---------------------------------------------------------------------------

document.addEventListener("DOMContentLoaded", function () {
    // Apply reader preferences on load (D-06)
    applyReaderPrefs();

    const resumeAnchor = document.body.dataset.resumeAnchor || "";
    const resumePct = parseFloat(document.body.dataset.resumePct || "0");

    // Initialize progress % display from saved value (before first scroll)
    const progressDisplay = document.getElementById("progress-display");
    if (progressDisplay) {
        progressDisplay.textContent = Math.round(resumePct * 100) + "%";
    }

    if (resumeAnchor) {
        const el = document.getElementById(resumeAnchor);
        if (el) {
            el.scrollIntoView({ behavior: "instant" });
            return;
        }
        // Anchor not found (stale) — fall through to pct-based resume
    }

    if (resumePct > 0) {
        const scrollable = document.documentElement.scrollHeight - window.innerHeight;
        if (scrollable > 0) {
            window.scrollTo(0, scrollable * resumePct);
        }
    }
});

// ---------------------------------------------------------------------------
// 2. Section Intersection Observer (D-07)
// ---------------------------------------------------------------------------
// CRITICAL: observe section[id] — SE section elements carry id attributes;
// h2/h3 headings do NOT. Verified live (SEH-02, Pitfall 1).

const sections = document.querySelectorAll("main section[id]");

if (sections.length > 0) {
    const observer = new IntersectionObserver(
        function (entries) {
            // Find topmost intersecting section (smallest non-negative top)
            const intersecting = entries
                .filter(function (e) { return e.isIntersecting; })
                .sort(function (a, b) {
                    return a.boundingClientRect.top - b.boundingClientRect.top;
                });
            if (intersecting.length > 0) {
                currentAnchorId = intersecting[0].target.id;

                // Update active TOC entry in panel (D-04)
                const tocPanelEl = document.getElementById("toc-panel");
                if (tocPanelEl) {
                    tocPanelEl.querySelectorAll(".reader-panel__toc-entry").forEach(function (link) {
                        if (link.getAttribute("href") === "#" + currentAnchorId) {
                            link.classList.add("chip", "chip--active");
                        } else {
                            link.classList.remove("chip", "chip--active");
                        }
                    });
                }
            }
        },
        {
            threshold: 0.1,
            rootMargin: "0px 0px -80% 0px",  // trigger when top 20% of section is in view
        }
    );

    sections.forEach(function (section) {
        observer.observe(section);
    });
}

// ---------------------------------------------------------------------------
// 3. Debounced scroll save (D-08) + progress % update + auto-hide reset
// ---------------------------------------------------------------------------

window.addEventListener("scroll", function () {
    // Update progress % display on every scroll event
    const pct = getProgressPct();
    const progressDisplay = document.getElementById("progress-display");
    if (progressDisplay) {
        progressDisplay.textContent = Math.round(pct * 100) + "%";
    }

    // Debounced save
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(saveProgress, DEBOUNCE_MS);

    // Reset auto-hide idle timer (D-01)
    resetIdleTimer();
}, { passive: true });

// ---------------------------------------------------------------------------
// 4. Tab close / navigate away save (D-08)
// ---------------------------------------------------------------------------

// visibilitychange fires when the tab is hidden (switch tabs, close, navigate away)
document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") {
        saveProgress();
    }
});

// beforeunload as belt-and-suspenders; sendBeacon is synchronous-compatible (Pitfall 2)
window.addEventListener("beforeunload", saveProgress);

// ---------------------------------------------------------------------------
// 6. Auto-hide chrome bar (D-01)
// ---------------------------------------------------------------------------

const chromeBar = document.querySelector(".reader-chrome");

/**
 * Reset idle timer — makes the chrome bar active and schedules a fade.
 * Called on scroll, mousemove over chrome bar, and focusin within chrome bar.
 */
function resetIdleTimer() {
    if (chromeBar) {
        chromeBar.classList.remove("reader-chrome--idle");
    }
    clearTimeout(idleTimer);
    idleTimer = setTimeout(function () {
        if (chromeBar) {
            chromeBar.classList.add("reader-chrome--idle");
        }
    }, IDLE_MS);
}

if (chromeBar) {
    chromeBar.addEventListener("mousemove", resetIdleTimer);
    chromeBar.addEventListener("focusin", resetIdleTimer);
}

// Start idle timer once DOM is ready
document.addEventListener("DOMContentLoaded", function () {
    resetIdleTimer();
});

// ---------------------------------------------------------------------------
// 7. Panel helpers (D-04, D-05)
// ---------------------------------------------------------------------------

const tocPanel = document.getElementById("toc-panel");
const settingsPanel = document.getElementById("settings-panel");
const tocBtn = document.getElementById("toc-btn");
const settingsBtn = document.getElementById("settings-btn");

/**
 * Open a panel: remove aria-hidden, add open class, mark button active.
 */
function openPanel(panel, btn) {
    if (!panel) return;
    panel.setAttribute("aria-hidden", "false");
    panel.classList.add("reader-panel--open");
    if (btn) {
        btn.setAttribute("aria-expanded", "true");
        btn.classList.add(btn.classList.contains("reader-chrome__toc-btn")
            ? "reader-chrome__toc-btn--active"
            : "reader-chrome__settings-btn--active");
    }
}

/**
 * Close a panel: set aria-hidden, remove open class, un-mark button.
 */
function closePanel(panel, btn) {
    if (!panel) return;
    panel.setAttribute("aria-hidden", "true");
    panel.classList.remove("reader-panel--open");
    if (btn) {
        btn.setAttribute("aria-expanded", "false");
        btn.classList.remove("reader-chrome__toc-btn--active");
        btn.classList.remove("reader-chrome__settings-btn--active");
    }
}

// ---------------------------------------------------------------------------
// 8. TOC panel toggle (D-04)
// ---------------------------------------------------------------------------

if (tocBtn) {
    tocBtn.addEventListener("click", function () {
        const isOpen = tocPanel && tocPanel.getAttribute("aria-hidden") === "false";
        if (isOpen) {
            closePanel(tocPanel, tocBtn);
        } else {
            // Close settings first if open (only one panel at a time)
            closePanel(settingsPanel, settingsBtn);
            openPanel(tocPanel, tocBtn);
        }
        resetIdleTimer();
    });
}

const tocPanelClose = document.getElementById("toc-panel-close");
if (tocPanelClose) {
    tocPanelClose.addEventListener("click", function () {
        closePanel(tocPanel, tocBtn);
        resetIdleTimer();
    });
}

// TOC entry links: close panel after navigation and reset idle timer
if (tocPanel) {
    tocPanel.querySelectorAll(".reader-panel__toc-entry").forEach(function (link) {
        link.addEventListener("click", function () {
            setTimeout(function () {
                closePanel(tocPanel, tocBtn);
                resetIdleTimer();
            }, 100);
        });
    });
}

// ---------------------------------------------------------------------------
// 9. Settings panel toggle + immediate CSS apply (D-05, D-06)
// ---------------------------------------------------------------------------

if (settingsBtn) {
    settingsBtn.addEventListener("click", function () {
        const isOpen = settingsPanel && settingsPanel.getAttribute("aria-hidden") === "false";
        if (isOpen) {
            closePanel(settingsPanel, settingsBtn);
        } else {
            // Close TOC first if open (only one panel at a time)
            closePanel(tocPanel, tocBtn);
            openPanel(settingsPanel, settingsBtn);
        }
        resetIdleTimer();
    });
}

const settingsPanelClose = document.getElementById("settings-panel-close");
if (settingsPanelClose) {
    settingsPanelClose.addEventListener("click", function () {
        closePanel(settingsPanel, settingsBtn);
        resetIdleTimer();
    });
}

// Settings toggle buttons: immediate CSS apply + fire-and-forget persist
document.querySelectorAll(".settings-toggle-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
        const key = btn.dataset.key;
        const value = btn.dataset.value;

        if (!key || !value) return;

        // 1. Apply CSS custom property immediately (D-06)
        // Map data-key to camelCase for PREF_CSS_MAP lookup
        const camelMap = {
            "reader.dark_mode":    "darkMode",
            "reader.font_family":  "fontFamily",
            "reader.font_size":    "fontSize",
            "reader.column_width": "columnWidth",
            "reader.line_height":  "lineHeight",
        };
        const camelKey = camelMap[key];
        if (camelKey) {
            applyReaderPrefs({ [camelKey]: value });
        }

        // 2. Update button group active state
        const group = btn.closest(".settings-btn-group");
        if (group) {
            group.querySelectorAll(".settings-toggle-btn").forEach(function (sibling) {
                sibling.classList.remove("chip--active");
            });
            btn.classList.add("chip--active");
        }

        // 3. Persist via fire-and-forget fetch POST (D-05)
        const fd = new FormData();
        fd.append("key", key);
        fd.append("value", value);
        fetch("/reader/settings", { method: "POST", body: fd });

        resetIdleTimer();
    });
});

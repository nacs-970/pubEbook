/**
 * reader.js — Reading progress tracking for pubEbook.
 *
 * Behaviors:
 *   D-10: Resume on page load — scroll to saved anchor or saved progress percentage.
 *   D-07: Section Intersection Observer — tracks the topmost visible section[id].
 *   D-08: Debounced scroll save — saves progress after 2s of no scrolling via sendBeacon.
 *   D-08: Tab close / navigate away — saves progress on visibilitychange + beforeunload.
 *   D-09: Auto-complete — fires POST /books/{slug}/complete when progress reaches 99%.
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

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

let currentAnchorId = "";
let scrollTimer = null;
let completeSent = false;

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

document.addEventListener("DOMContentLoaded", function () {
    const resumeAnchor = document.body.dataset.resumeAnchor || "";
    const resumePct = parseFloat(document.body.dataset.resumePct || "0");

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
// 3. Debounced scroll save (D-08)
// ---------------------------------------------------------------------------

window.addEventListener("scroll", function () {
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(saveProgress, DEBOUNCE_MS);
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

/**
 * Automated presentation player for synchronization with audio.
 */

window.__revealReady = false;
window.__presentationFinished = false;
window.__currentSlideIndex = 0;

/**
 * Automatically scrolls the code container on the active slide so that
 * the highlighted line(s) are centered in the visible window.
 */
function scrollToActiveHighlight() {
    const slide = window.Reveal ? window.Reveal.getCurrentSlide() : null;
    if (!slide) return;
    const codeBox = slide.querySelector('.code-content');
    if (!codeBox) return;

    const allHl = slide.querySelectorAll('table tr.highlight-line, .highlight-line');
    if (allHl && allHl.length > 0) {
        const firstHl = allHl[0];
        const lastHl = allHl[allHl.length - 1];
        const hlTop = firstHl.offsetTop;
        const hlBottom = lastHl.offsetTop + lastHl.clientHeight;
        const hlHeight = hlBottom - hlTop;
        const boxHeight = codeBox.clientHeight;
        const targetScroll = Math.max(0, hlTop - (boxHeight / 2) + (hlHeight / 2));
        codeBox.scrollTop = targetScroll;
    }
}
window.scrollToActiveHighlight = scrollToActiveHighlight;

document.addEventListener("DOMContentLoaded", () => {
    if (window.Reveal) {
        Reveal.on("ready", (event) => {
            window.__revealReady = true;
            window.__currentSlideIndex = event.indexh;
            scrollToActiveHighlight();
            setTimeout(scrollToActiveHighlight, 80);
            console.log("[Player] Reveal.js initialized on slide:", event.indexh);
        });

        Reveal.on("slidechanged", (event) => {
            window.__currentSlideIndex = event.indexh;
            scrollToActiveHighlight();
            setTimeout(scrollToActiveHighlight, 80);
            console.log("[Player] Slide changed to:", event.indexh);
        });
    }
});

/**
 * Executes the timeline sequentially.
 * @param {Array<{slideIndex: number, duration: number}>} timeline 
 */
window.playTimeline = async function(timeline) {
    console.log("[Player] Starting automated timeline execution:", timeline);
    if (!window.Reveal) {
        console.error("[Player] Reveal.js not found!");
        window.__presentationFinished = true;
        return;
    }

    for (let i = 0; i < timeline.length; i++) {
        const item = timeline[i];
        console.log(`[Player] Advancing to slide ${item.slideIndex} for ${item.duration}s`);
        
        Reveal.slide(item.slideIndex, 0);
        window.__currentSlideIndex = item.slideIndex;

        // Auto-center the highlighted code block immediately
        scrollToActiveHighlight();
        setTimeout(scrollToActiveHighlight, 50);

        // Wait for slide duration
        const durationMs = Math.max(200, Math.round(item.duration * 1000));
        await new Promise((resolve) => setTimeout(resolve, durationMs));
    }

    console.log("[Player] Timeline execution complete.");
    window.__presentationFinished = true;
};

/**
 * Manual step advance helper
 */
window.advanceToSlide = function(index) {
    if (window.Reveal) {
        Reveal.slide(index, 0);
        window.__currentSlideIndex = index;
        scrollToActiveHighlight();
    }
};

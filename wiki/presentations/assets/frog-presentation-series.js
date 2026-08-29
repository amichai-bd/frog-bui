(function () {
  "use strict";

  const slides = Array.from(document.querySelectorAll("[data-slide]"));
  if (!slides.length) return;

  const previous = document.getElementById("previous");
  const next = document.getElementById("next");
  const counter = document.getElementById("counter");
  const progress = document.getElementById("progress-bar");
  const fullscreen = document.getElementById("fullscreen");
  const deckTitle = document.querySelector("h1")?.textContent?.trim() || document.title;

  function requestedSlide() {
    const match = window.location.hash.match(/^#slide-(\d+)$/);
    if (!match) return 0;
    return Math.min(Math.max(Number(match[1]) - 1, 0), slides.length - 1);
  }

  let active = requestedSlide();

  function show(index, replaceHash) {
    active = Math.min(Math.max(index, 0), slides.length - 1);
    slides.forEach((slide, slideIndex) => {
      const isActive = slideIndex === active;
      slide.hidden = !isActive;
      slide.classList.toggle("is-active", isActive);
      slide.setAttribute("aria-current", isActive ? "step" : "false");
    });

    if (previous) previous.disabled = active === 0;
    if (next) next.disabled = active === slides.length - 1;
    if (counter) counter.textContent = `${active + 1} / ${slides.length}`;
    if (progress) {
      progress.style.width = `${((active + 1) / slides.length) * 100}%`;
      progress.parentElement?.setAttribute("aria-valuenow", String(active + 1));
      progress.parentElement?.setAttribute("aria-valuemax", String(slides.length));
    }

    const hash = `#slide-${active + 1}`;
    if (window.location.hash !== hash) {
      const method = replaceHash ? "replaceState" : "pushState";
      window.history[method](null, "", hash);
    }
    document.title = `${active + 1}/${slides.length} · ${deckTitle}`;
    slides[active].focus({ preventScroll: true });
  }

  previous?.addEventListener("click", () => show(active - 1));
  next?.addEventListener("click", () => show(active + 1));
  fullscreen?.addEventListener("click", async () => {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
      else await document.exitFullscreen();
    } catch (_) {
      /* Fullscreen availability is browser-controlled; deck navigation still works. */
    }
  });

  document.addEventListener("fullscreenchange", () => {
    if (fullscreen) {
      fullscreen.textContent = document.fullscreenElement ? "Exit full screen" : "Full screen";
      fullscreen.setAttribute("aria-pressed", document.fullscreenElement ? "true" : "false");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const forward = ["ArrowRight", "PageDown", " "];
    const backward = ["ArrowLeft", "PageUp"];
    if (forward.includes(event.key)) {
      event.preventDefault();
      show(active + 1);
    } else if (backward.includes(event.key)) {
      event.preventDefault();
      show(active - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      show(0);
    } else if (event.key === "End") {
      event.preventDefault();
      show(slides.length - 1);
    } else if (event.key.toLowerCase() === "f") {
      event.preventDefault();
      fullscreen?.click();
    }
  });

  window.addEventListener("hashchange", () => show(requestedSlide(), true));
  show(active, true);
})();

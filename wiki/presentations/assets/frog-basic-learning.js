(function () {
  "use strict";

  for (const walkthrough of document.querySelectorAll("[data-walk]")) {
    const steps = Array.from(walkthrough.querySelectorAll("[data-walk-step]"));
    const back = walkthrough.querySelector("[data-walk-back]");
    const next = walkthrough.querySelector("[data-walk-next]");
    let active = 0;

    function show(index) {
      active = Math.max(0, Math.min(index, steps.length - 1));
      steps.forEach((step, position) => { step.hidden = position !== active; });
      back.disabled = active === 0;
      next.disabled = active === steps.length - 1;
    }

    back.addEventListener("click", () => show(active - 1));
    next.addEventListener("click", () => show(active + 1));
    show(0);
  }

  // Let native focused controls activate without advancing the enclosing deck.
  document.addEventListener("keydown", (event) => {
    if ((event.key === " " || event.key === "Enter") &&
        event.target instanceof Element && event.target.closest("button, a")) {
      event.stopImmediatePropagation();
    }
  });
})();

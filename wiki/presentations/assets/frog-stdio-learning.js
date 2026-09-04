(function () {
  "use strict";

  const dialog = document.getElementById("learning-dialog");
  const title = document.getElementById("learning-dialog-title");
  const body = document.getElementById("learning-dialog-body");
  const close = document.getElementById("learning-dialog-close");
  const guide = document.getElementById("presenter-guide");
  let returnFocus = null;

  if (!dialog || !title || !body || !close || !guide) return;

  function activeSlide() {
    return document.querySelector("[data-slide].is-active");
  }

  function openLearningLayer(template, trigger) {
    if (!template) return;
    const heading = template.dataset.title || "Presenter learning";
    title.textContent = heading;
    body.replaceChildren(template.content.cloneNode(true));
    returnFocus = trigger || document.activeElement;
    document.body.classList.add("learning-open");
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    close.focus({preventScroll: true});
  }

  function closeLearningLayer() {
    if (typeof dialog.close === "function" && dialog.open) dialog.close();
    else dialog.removeAttribute("open");
    document.body.classList.remove("learning-open");
    if (returnFocus instanceof HTMLElement) returnFocus.focus({preventScroll: true});
  }

  guide.addEventListener("click", () => {
    const slide = activeSlide();
    const templateId = slide?.dataset.guide;
    openLearningLayer(templateId ? document.getElementById(templateId) : null, guide);
  });

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-deep-dive]");
    if (!trigger) return;
    const template = document.getElementById(trigger.dataset.deepDive);
    openLearningLayer(template, trigger);
  });

  close.addEventListener("click", closeLearningLayer);
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeLearningLayer();
  });
  dialog.addEventListener("close", () => {
    document.body.classList.remove("learning-open");
  });

  document.addEventListener("keydown", (event) => {
    if (dialog.open || dialog.hasAttribute("open")) {
      if (event.key === "Escape") closeLearningLayer();
      event.stopImmediatePropagation();
      return;
    }
    if (!event.altKey && !event.ctrlKey && !event.metaKey && event.key.toLowerCase() === "g") {
      event.preventDefault();
      event.stopImmediatePropagation();
      guide.click();
    }
  });
})();

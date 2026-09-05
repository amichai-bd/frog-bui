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

  function isOpen() {
    return dialog.open || dialog.hasAttribute("open");
  }

  function restoreFocus() {
    document.body.classList.remove("learning-open");
    if (returnFocus instanceof HTMLElement && returnFocus.isConnected) {
      returnFocus.focus({preventScroll: true});
    }
    returnFocus = null;
  }

  function openLearningLayer(template, trigger) {
    if (!template) return;
    title.textContent = template.dataset.title || "Presenter learning";
    body.replaceChildren(template.content.cloneNode(true));
    dialog.dataset.kind = template.dataset.kind || "guide";
    returnFocus = trigger || document.activeElement;
    document.body.classList.add("learning-open");
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    close.focus({preventScroll: true});
  }

  function closeLearningLayer() {
    if (!isOpen()) return;
    if (typeof dialog.close === "function" && dialog.open) dialog.close();
    else {
      dialog.removeAttribute("open");
      restoreFocus();
    }
  }

  guide.addEventListener("click", () => {
    const templateId = activeSlide()?.dataset.guide;
    openLearningLayer(templateId ? document.getElementById(templateId) : null, guide);
  });

  document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) return;
    const trigger = event.target.closest("[data-deep-dive]");
    if (!trigger) return;
    openLearningLayer(document.getElementById(trigger.dataset.deepDive), trigger);
  });

  close.addEventListener("click", closeLearningLayer);
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeLearningLayer();
  });
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeLearningLayer();
  });
  dialog.addEventListener("close", restoreFocus);

  document.addEventListener("keydown", (event) => {
    if (isOpen()) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeLearningLayer();
      }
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

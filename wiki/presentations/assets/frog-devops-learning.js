(() => {
  "use strict";
  const dialog = document.getElementById("learning-dialog");
  const title = document.getElementById("learning-dialog-title");
  const body = document.getElementById("learning-dialog-body");
  const guideButton = document.getElementById("presenter-guide");
  const closeButton = document.getElementById("learning-dialog-close");

  function openTemplate(id, fallbackTitle) {
    const template = document.getElementById(id);
    if (!template || !dialog || !title || !body) return;
    title.textContent = template.dataset.title || fallbackTitle;
    body.replaceChildren(template.content.cloneNode(true));
    dialog.showModal();
  }

  guideButton?.addEventListener("click", () => {
    const active = document.querySelector("[data-slide].is-active");
    if (active?.dataset.guide) openTemplate(active.dataset.guide, "Presenter guide");
  });
  document.querySelectorAll("[data-open]").forEach((button) => {
    button.addEventListener("click", () => openTemplate(button.dataset.open, button.textContent.trim()));
  });
  closeButton?.addEventListener("click", () => dialog?.close());
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  document.addEventListener("keydown", (event) => {
    if (dialog?.open && event.key !== "Escape") {
      event.stopImmediatePropagation();
      return;
    }
    if (!event.altKey && !event.ctrlKey && !event.metaKey && event.key.toLowerCase() === "g" && !dialog?.open) {
      event.preventDefault();
      guideButton?.click();
    }
  }, true);
})();

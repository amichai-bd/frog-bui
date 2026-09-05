(() => {
  "use strict";
  const dialog = document.getElementById("learning-dialog");
  const title = document.getElementById("learning-dialog-title");
  const body = document.getElementById("learning-dialog-body");
  const guideButton = document.getElementById("presenter-guide");
  const closeButton = document.getElementById("learning-dialog-close");
  let returnFocus = null;

  function openTemplate(id, fallbackTitle, trigger) {
    const template = document.getElementById(id);
    if (!template || !dialog || !title || !body) return;
    returnFocus = trigger instanceof HTMLElement ? trigger : document.activeElement;
    title.textContent = template.dataset.title || fallbackTitle;
    body.replaceChildren(template.content.cloneNode(true));
    dialog.dataset.kind = template.dataset.kind || "guide";
    dialog.showModal();
  }

  guideButton?.addEventListener("click", () => {
    const active = document.querySelector("[data-slide].is-active");
    if (active?.dataset.guide) openTemplate(active.dataset.guide, "Presenter guide", guideButton);
  });
  document.querySelectorAll("[data-open]").forEach((trigger) => {
    trigger.setAttribute("aria-haspopup", "dialog");
    if (trigger.dataset.tip) {
      const tip = document.createElement("span");
      tip.className = "concept-tip";
      tip.id = `${trigger.dataset.open}-tip`;
      tip.setAttribute("role", "tooltip");
      tip.textContent = trigger.dataset.tip;
      trigger.append(tip);
      trigger.setAttribute("aria-describedby", tip.id);
    }
    trigger.addEventListener("click", () => openTemplate(trigger.dataset.open, trigger.textContent.trim(), trigger));
  });
  closeButton?.addEventListener("click", () => dialog?.close());
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog?.addEventListener("close", () => {
    if (returnFocus instanceof HTMLElement && returnFocus.isConnected) {
      returnFocus.focus({ preventScroll: true });
    }
    returnFocus = null;
  });
  document.addEventListener("keydown", (event) => {
    if (document.querySelector(".replay-dialog[open]")) return;
    if (dialog?.open && event.key !== "Escape") {
      event.stopImmediatePropagation();
      return;
    }
    const trigger = event.target instanceof Element ? event.target.closest("[data-open]") : null;
    if (trigger && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (!event.repeat) openTemplate(trigger.dataset.open, trigger.textContent.trim(), trigger);
      return;
    }
    if (!event.altKey && !event.ctrlKey && !event.metaKey && event.key.toLowerCase() === "g" && !dialog?.open) {
      event.preventDefault();
      guideButton?.click();
    }
  }, true);
})();

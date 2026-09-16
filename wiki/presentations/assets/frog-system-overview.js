(function () {
  "use strict";
  const dialog = document.getElementById("learning-dialog");
  const body = document.getElementById("learning-dialog-body");
  const title = document.getElementById("learning-dialog-title");
  const close = document.getElementById("learning-dialog-close");
  const guide = document.getElementById("presenter-guide");
  let returnFocus = null;

  // Project readable excerpts directly from the maintained SVG recording.
  // Row selections omit context, never rewrite captured commands or results.
  const screenRows = [3, 4, 6, 30, 31];
  const readRows = [2, 4, 6];
  const excerptRows = {
    "frog-cli-load.svg": [[2, 15, 17, 18, 19, 20, 28], [2, 3, 5, 6, 7, 8, 15], [2, 3, 5, 6, 7, 15, 17], readRows, screenRows],
    "frog-cli-keyboard.svg": [readRows, screenRows, [2, 3, 5, 11, 12, 14, 16, 18], readRows, screenRows],
    "frog-cli-connect.svg": [readRows, screenRows, [2, 4, 5, 6, 9, 11]],
    "frog-cli-validation.svg": [[2, 4], [4, 6, 7, 8, 9, 17], [2, 4], [4, 7, 17, 19, 21, 22, 24], [2, 4], [2, 4, 6, 7, 9, 18]]
  };
  function updateExcerpts() {
    document.querySelectorAll(".replay-dialog[open] .svg-replay").forEach(player => {
      const iframe = player.querySelector("iframe");
      const svg = iframe.contentDocument?.documentElement;
      const recording = svg?.querySelector("#recording");
      if (!recording || !svg.getCurrentTime) return;
      let excerpt = player.querySelector("[data-recorded-excerpt]");
      if (!excerpt) {
        const label = document.createElement("p");
        label.className = "excerpt-label";
        label.textContent = "Selected recorded lines · omitted rows remain in the original SVG below";
        excerpt = document.createElement("pre");
        excerpt.dataset.recordedExcerpt = "";
        excerpt.setAttribute("aria-label", "Selected original recording lines");
        player.prepend(label, excerpt);
        iframe.classList.add("excerpt-source");
        iframe.tabIndex = -1;
        iframe.setAttribute("aria-hidden", "true");
      }
      const metadata = JSON.parse(recording.textContent);
      const milliseconds = (svg.getCurrentTime() * 1000) % metadata.duration_ms;
      const index = Math.max(0, metadata.frames.findLastIndex(frame => frame.start_ms <= milliseconds));
      if (excerpt.dataset.frame === String(index)) return;
      excerpt.dataset.frame = String(index);
      const frame = metadata.frames[index];
      const fraction = (frame.start_ms + frame.hold_ms / 2) / metadata.duration_ms;
      const rows = new Map();
      svg.querySelectorAll("g.motion > use").forEach(use => {
        let visibility = use.getAttribute("visibility");
        const animation = use.querySelector("animate");
        if (animation) {
          const values = animation.getAttribute("values").split(";");
          animation.getAttribute("keyTimes").split(";").forEach((time, i) => {
            if (Number(time) <= fraction) visibility = values[i];
          });
        }
        if (visibility === "visible") {
          const text = svg.getElementById(use.getAttribute("href").slice(1)).textContent;
          rows.set(Number(use.getAttribute("y")) / 16, text.trimEnd());
        }
      });
      const filename = new URL(iframe.src).pathname.split("/").pop();
      const selected = excerptRows[filename]?.[index] || [1, 3, 4, 5, 6, 27, 28];
      excerpt.textContent = selected.filter(row => rows.has(row)).map(row => rows.get(row)).join("\n");
    });
  }
  setInterval(updateExcerpts, 100);

  function selectTab(tab) {
    const group = tab.closest(".guide");
    group.querySelectorAll("[data-tab]").forEach(item => {
      const selected = item === tab;
      item.setAttribute("aria-selected", String(selected));
      item.tabIndex = selected ? 0 : -1;
    });
    group.querySelectorAll("[data-panel]").forEach(panel => {
      panel.hidden = panel.dataset.panel !== tab.dataset.tab;
    });
  }
  function openLayer(id, trigger) {
    const template = document.getElementById(id);
    if (!template) return;
    returnFocus = trigger;
    title.textContent = template.dataset.title;
    body.replaceChildren(template.content.cloneNode(true));
    body.scrollTop = 0;
    body.querySelectorAll("[data-tab]").forEach((tab, index) => {
      tab.id = `active-guide-tab-${index}`;
      tab.setAttribute("aria-controls", `active-guide-panel-${index}`);
      const panel = body.querySelector(`[data-panel="${index}"]`);
      panel.id = `active-guide-panel-${index}`;
      panel.setAttribute("aria-labelledby", tab.id);
    });
    dialog.showModal();
    close.focus({preventScroll:true});
  }
  guide.addEventListener("click", () => openLayer(document.querySelector("[data-slide].is-active").dataset.guide, guide));
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    body.replaceChildren();
    returnFocus?.focus({preventScroll:true});
    returnFocus = null;
  });
  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-deep-dive]");
    if (trigger) openLayer(trigger.dataset.deepDive, trigger);
    const tab = event.target.closest("[data-tab]");
    if (tab) selectTab(tab);
    if (event.target.closest("[data-jump]")) dialog.close();
    const stepButton = event.target.closest("[data-step-next], [data-step-back]");
    if (!stepButton) return;
    const stepper = stepButton.closest("[data-stepper]");
    const frames = [...stepper.querySelectorAll("[data-step]")];
    let index = frames.findIndex(frame => !frame.hidden);
    index += stepButton.hasAttribute("data-step-next") ? 1 : -1;
    index = Math.max(0, Math.min(index, frames.length - 1));
    frames.forEach((frame, i) => { frame.hidden = i !== index; });
    stepper.querySelector("[data-step-back]").disabled = index === 0;
    stepper.querySelector("[data-step-next]").disabled = index === frames.length - 1;
    const count = stepper.querySelector("[data-step-count]");
    count.setAttribute("aria-live", "polite");
    count.textContent = `${index + 1} / ${frames.length}`;
  });

  // Runs before shared navigation: preserve native controls and modal keys.
  document.addEventListener("keydown", event => {
    const activeDialog = document.querySelector("dialog[open]");
    if (activeDialog) {
      if (event.key === "Tab") {
        const controls = [...activeDialog.querySelectorAll(
          "button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex='-1'])"
        )].filter(item => item.tabIndex >= 0 && item.getClientRects().length);
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && (event.target === first || !activeDialog.contains(event.target))) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && (event.target === last || !activeDialog.contains(event.target))) {
          event.preventDefault();
          first?.focus();
        }
      }
      const tab = event.target.closest("[data-tab]");
      if (tab && ["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        const tabs = [...tab.parentElement.querySelectorAll("[data-tab]")];
        let index = tabs.indexOf(tab);
        if (event.key === "Home") index = 0;
        else if (event.key === "End") index = tabs.length - 1;
        else index = (index + (event.key === "ArrowLeft" ? 1 : -1) + tabs.length) % tabs.length;
        selectTab(tabs[index]);
        tabs[index].focus();
      }
      event.stopImmediatePropagation();
      return; // Native Escape and Tab remain available to the dialog.
    }
    if (event.target.closest("button,a,input,select,textarea,[contenteditable]")) {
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

(function () {
  "use strict";
  const dialog = document.getElementById("learning-dialog");
  const body = document.getElementById("learning-dialog-body");
  const title = document.getElementById("learning-dialog-title");
  const close = document.getElementById("learning-dialog-close");
  const guide = document.getElementById("presenter-guide");
  const recordings = JSON.parse(document.getElementById("overview-recorded-frames").textContent);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let returnFocus = null;
  let playback = null;

  // Color tokens without changing the source's characters or whitespace.
  function highlightSources() {
    body.querySelectorAll("[data-source-excerpt]").forEach(code => {
      const original = code.textContent;
      const tokens = /\/\/[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'|\b(?:assign|always_comb|begin|end|if|else|return|def|class|int|void|logic|function|endfunction|static|const|for|import|from|module|endmodule)\b|\b(?:data_shift|next_data_shift|bit_count|rx_data|rx_valid|frog_keyboard_decode_set2)\b|\b(?:0x[\da-fA-F]+|\d+)\b/g;
      const output = document.createDocumentFragment();
      let end = 0;
      for (const match of original.matchAll(tokens)) {
        output.append(original.slice(end, match.index));
        const span = document.createElement("span");
        span.className = match[0].startsWith("//") ? "syntax-comment" :
          /^["']/.test(match[0]) ? "syntax-string" :
          /^(?:data_shift|next_data_shift|bit_count|rx_data|rx_valid|frog_keyboard)/.test(match[0]) ? "syntax-focus" :
          /^\d/.test(match[0]) ? "syntax-number" : "syntax-keyword";
        span.textContent = match[0]; output.append(span);
        end = match.index + match[0].length;
      }
      output.append(original.slice(end)); code.replaceChildren(output);
    });
  }
  function selectTab(tab) {
    const group = tab.closest(".guide");
    group.querySelectorAll("[data-tab]").forEach(item => {
      const selected = item === tab;
      item.setAttribute("aria-selected", String(selected)); item.tabIndex = selected ? 0 : -1;
    });
    group.querySelectorAll("[data-panel]").forEach(panel => { panel.hidden = panel.dataset.panel !== tab.dataset.tab; });
    body.scrollTop = 0;
  }
  function openLayer(id, trigger) {
    const template = document.getElementById(id);
    if (!template) return;
    // Nested source previews keep the originating slide control as the return target.
    if (!dialog.open) returnFocus = trigger;
    title.textContent = template.dataset.title;
    body.replaceChildren(template.content.cloneNode(true)); body.scrollTop = 0;
    body.querySelectorAll("[data-tab]").forEach((tab, index) => {
      tab.id = `active-guide-tab-${index}`;
      tab.setAttribute("aria-controls", `active-guide-panel-${index}`);
      const panel = tab.closest(".guide").querySelector(`[data-panel="${tab.dataset.tab}"]`);
      panel.id = `active-guide-panel-${index}`; panel.setAttribute("aria-labelledby", tab.id);
    });
    highlightSources(); if (!dialog.open) dialog.showModal(); close.focus({preventScroll: true});
  }
  guide.addEventListener("click", () => openLayer(document.querySelector("[data-slide].is-active").dataset.guide, guide));
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    body.replaceChildren(); returnFocus?.focus({preventScroll: true}); returnFocus = null;
  });

  // Source-verified text frames avoid cross-origin SVG iframe access on file://.
  // Original recordings and other lectures retain their own unchanged SVG player.
  function position() {
    return Math.min(playback.record.duration_ms,
      playback.offset + (playback.playing ? performance.now() - playback.started : 0));
  }
  function renderReplay() {
    if (!playback) return;
    const {record, mount} = playback;
    const milliseconds = position();
    if (milliseconds >= record.duration_ms && playback.playing) {
      playback.offset = record.duration_ms; playback.playing = false;
    }
    let index = 0;
    record.frames.forEach((frame, i) => { if (frame.start_ms <= milliseconds) index = i; });
    const frame = record.frames[index];
    mount.querySelector("[data-recorded-excerpt]").textContent = frame.text;
    mount.querySelector("[data-replay-caption]").textContent = `${frame.chapter}: ${frame.action}`;
    const seek = mount.querySelector("[data-replay-seek]");
    seek.value = String(milliseconds / 1000);
    seek.setAttribute("aria-valuetext", `${Math.floor(milliseconds / 1000)} seconds. ${frame.chapter}. ${frame.action}`);
    mount.querySelector("[data-replay-time]").textContent = `${Math.floor(milliseconds / 1000)} / ${Math.ceil(record.duration_ms / 1000)} s`;
    const play = mount.querySelector("[data-replay-play]");
    play.textContent = playback.playing ? "Pause" : "Play";
    play.setAttribute("aria-pressed", String(playback.playing));
  }
  function pauseReplay() {
    if (!playback) return;
    playback.offset = position(); playback.playing = false; renderReplay();
  }
  function openReplay(id, trigger) {
    const target = document.getElementById(id), record = recordings[id];
    if (!target || !record) return;
    const mount = target.querySelector("[data-replay-mount]");
    mount.replaceChildren(target.querySelector("template").content.cloneNode(true));
    playback = {dialog: target, record, mount, trigger, offset: 0, started: performance.now(), playing: !reducedMotion.matches};
    const seek = mount.querySelector("[data-replay-seek]"); seek.max = String(record.duration_ms / 1000);
    seek.addEventListener("input", () => {
      playback.offset = Number(seek.value) * 1000; playback.playing = false; renderReplay();
    });
    mount.querySelector("[data-replay-play]").addEventListener("click", () => {
      if (playback.playing) pauseReplay();
      else {
        if (playback.offset >= record.duration_ms) playback.offset = 0;
        playback.started = performance.now(); playback.playing = true; renderReplay();
      }
    });
    mount.querySelector("[data-replay-restart]").addEventListener("click", () => {
      playback.offset = 0; playback.started = performance.now(); playback.playing = true; renderReplay();
    });
    target.showModal(); renderReplay(); target.querySelector("[data-replay-close]").focus({preventScroll: true});
  }
  document.querySelectorAll(".replay-dialog").forEach(target => {
    target.querySelector("[data-replay-close]").addEventListener("click", () => target.close());
    target.addEventListener("close", () => {
      if (playback?.dialog !== target) return;
      const trigger = playback.trigger; playback = null;
      target.querySelector("[data-replay-mount]").replaceChildren(); trigger.focus({preventScroll: true});
    });
  });
  setInterval(() => { if (playback?.playing) renderReplay(); }, 100);
  document.addEventListener("visibilitychange", () => { if (document.hidden) pauseReplay(); });
  reducedMotion.addEventListener("change", () => { if (reducedMotion.matches) pauseReplay(); });

  document.addEventListener("click", event => {
    const view = event.target.closest("[data-view]");
    if (view) {
      const group = view.closest("[data-view-switch]");
      group.querySelectorAll("[data-view]").forEach(item => {
        const selected = item === view;
        item.setAttribute("aria-selected", String(selected)); item.tabIndex = selected ? 0 : -1;
      });
      group.querySelectorAll("[data-view-panel]").forEach(panel => { panel.hidden = panel.dataset.viewPanel !== view.dataset.view; });
    }
    const loop = event.target.closest("[data-workflow]");
    if (loop) {
      const group = loop.closest(".workflow"), mode = loop.dataset.workflow;
      const stages = {all: [0,1,2,3,4,5,6,7,8], test: [3,4], gate: [3,4,5,6], human: [3,4,5,6,7]};
      const captions = {
        all: "Human alignment and acceptance surround bounded agent work.",
        test: "Test failure returns to Code + spec, then the test runs again.",
        gate: "A failed automated gate returns to Code + spec; relevant checks rerun before resubmission.",
        human: "A human change request returns to Code + spec; revalidate and resubmit for human review."
      };
      group.dataset.highlight = mode;
      group.querySelectorAll("[data-workflow-stage]").forEach(item => item.classList.toggle("muted-stage", !stages[mode].includes(Number(item.dataset.workflowStage))));
      group.querySelectorAll("[data-workflow]").forEach(item => item.setAttribute("aria-pressed", String(item === loop)));
      group.querySelector("[data-workflow-caption]").textContent = captions[mode];
    }
    const trigger = event.target.closest("[data-deep-dive]");
    if (trigger) openLayer(trigger.dataset.deepDive, trigger);
    const replay = event.target.closest("[data-replay-open]");
    if (replay) openReplay(replay.dataset.replayOpen, replay);
    const tab = event.target.closest("[data-tab]"); if (tab) selectTab(tab);
    if (event.target.closest("[data-jump]")) dialog.close();
    const raster = event.target.closest("[data-raster-next]")?.closest("[data-raster]");
    if (raster) {
      const frames = [...raster.querySelectorAll("[data-raster-frame]")];
      const next = (frames.findIndex(frame => !frame.hidden) + 1) % frames.length;
      frames.forEach((frame, i) => { frame.hidden = i !== next; });
      raster.querySelectorAll("[data-glyph-row]").forEach(row => row.classList.toggle("selected", Number(row.dataset.glyphRow) === next));
      raster.querySelector("[data-raster-count]").textContent = `${next + 1} / 16`;
    }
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
    count.setAttribute("aria-live", "polite"); count.textContent = `${index + 1} / ${frames.length}`;
  });

  // Register before overview navigation, so modal/form keys never advance slides.
  document.addEventListener("keydown", event => {
    const activeDialog = playback?.dialog.open ? playback.dialog : document.querySelector("dialog[open]");
    if (activeDialog) {
      if (event.key === "Tab") {
        const controls = [...activeDialog.querySelectorAll(
          "button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex='-1'])"
        )].filter(item => item.tabIndex >= 0 && item.getClientRects().length);
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && (event.target === first || !activeDialog.contains(event.target))) {
          event.preventDefault(); last?.focus();
        } else if (!event.shiftKey && (event.target === last || !activeDialog.contains(event.target))) {
          event.preventDefault(); first?.focus();
        }
      }
      const tab = event.target.closest("[data-tab]");
      if (tab && ["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        const tabs = [...tab.parentElement.querySelectorAll("[data-tab]")];
        let index = tabs.indexOf(tab);
        const rtl = tab.closest("[dir]")?.dir === "rtl";
        if (event.key === "Home") index = 0;
        else if (event.key === "End") index = tabs.length - 1;
        else index = (index + ((event.key === "ArrowLeft") === rtl ? 1 : -1) + tabs.length) % tabs.length;
        selectTab(tabs[index]); tabs[index].focus();
      }
      event.stopImmediatePropagation(); return;
    }
    const view = event.target.closest("[data-view]");
    if (view && ["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      const tabs = [...view.parentElement.querySelectorAll("[data-view]")];
      const index = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 :
        (tabs.indexOf(view) + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tabs[index].click(); tabs[index].focus();
    }
    if (event.target.closest("button,a,input,select,textarea,[contenteditable]")) {
      event.stopImmediatePropagation(); return;
    }
    if (!event.altKey && !event.ctrlKey && !event.metaKey && event.key.toLowerCase() === "g") {
      event.preventDefault(); event.stopImmediatePropagation(); guide.click();
    }
  });
})();



/* Overview semantic navigation */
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
    const id = window.location.hash.slice(1);
    const semantic = slides.findIndex(slide => slide.id === id);
    if (semantic >= 0) return semantic;
    // Numeric links address the new 30-slide route; canonical URLs are semantic.
    const match = id.match(/^slide-(\d+)$/);
    return match ? Math.min(Math.max(Number(match[1]) - 1, 0), slides.length - 1) : 0;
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

    const hash = `#${slides[active].id}`;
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

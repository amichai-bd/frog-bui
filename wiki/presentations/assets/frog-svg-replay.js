(function () {
  "use strict";
  const players = new Set();
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function initialize(player) {
    if (player.dataset.initialized) return;
    player.dataset.initialized = "true";
    const frame = player.querySelector("iframe");
    const play = player.querySelector("[data-replay-play]");
    const restart = player.querySelector("[data-replay-restart]");
    const seek = player.querySelector("[data-replay-seek]");
    const caption = player.querySelector("[data-replay-caption]");
    const time = player.querySelector("[data-replay-time]");
    let svg, metadata, playing = !reducedMotion.matches, lastIndex = -1;

    function update() {
      if (!svg) return;
      const seconds = svg.getCurrentTime() % (metadata.duration_ms / 1000);
      seek.value = String(seconds);
      time.textContent = `${Math.floor(seconds)} / ${Math.ceil(metadata.duration_ms / 1000)} s`;
      let index = metadata.frames.findLastIndex(f => f.start_ms <= seconds * 1000);
      index = Math.max(0, index);
      if (index !== lastIndex) {
        const current = metadata.frames[index];
        caption.textContent = `${current.chapter}: ${current.action}`;
        seek.setAttribute("aria-valuetext", `${Math.floor(seconds)} seconds. ${current.chapter}. ${current.action}`);
        lastIndex = index;
      }
      play.textContent = playing ? "Pause" : "Play";
      play.setAttribute("aria-pressed", String(playing));
    }

    function active() {
      const dialog = player.closest("dialog");
      return player.isConnected && !document.hidden && (!dialog || dialog.open);
    }

    function synchronize() {
      if (!svg) return;
      if (playing && active()) svg.unpauseAnimations();
      else svg.pauseAnimations();
      update();
    }

    function loaded() {
      try {
        svg = frame.contentDocument?.documentElement;
        if (!svg || typeof svg.pauseAnimations !== "function") throw new Error("Unavailable SVG document");
        metadata = JSON.parse(svg.getElementById("recording").textContent);
        seek.max = String(metadata.duration_ms / 1000 - 0.001);
        svg.pauseAnimations();
        svg.setCurrentTime(0);
        if (playing) svg.classList.add("motion-enabled");
        for (const control of [play, restart, seek]) control.disabled = false;
        synchronize();
      } catch (_) {
        svg = null;
        caption.textContent = "Playback controls need the published site or a local HTTP preview. The standalone SVG remains available below.";
      }
    }
    frame.addEventListener("load", loaded);
    if (frame.contentDocument?.getElementById("recording")) loaded();
    play.addEventListener("click", () => {
      if (!svg) return;
      playing = !playing;
      if (playing) svg.classList.add("motion-enabled");
      synchronize();
    });
    restart.addEventListener("click", () => {
      if (!svg) return;
      playing = true;
      svg.classList.add("motion-enabled");
      svg.setCurrentTime(0);
      synchronize();
    });
    seek.addEventListener("input", () => {
      if (!svg) return;
      playing = false;
      svg.classList.add("motion-enabled");
      svg.setCurrentTime(Number(seek.value));
      synchronize();
    });
    players.add({player, synchronize, reduce() {
      playing = false;
      synchronize();
    }});
  }

  function discover() {
    document.querySelectorAll(".svg-replay").forEach(initialize);
  }
  document.querySelectorAll("[data-replay-open]").forEach(button => {
    const dialog = document.getElementById(button.dataset.replayOpen);
    const content = dialog.querySelector("[data-replay-mount]");
    button.addEventListener("click", () => {
      content.replaceChildren(dialog.querySelector("template").content.cloneNode(true));
      dialog.showModal();
      discover();
    });
    dialog.querySelector("[data-replay-close]").addEventListener("click", () => dialog.close());
    dialog.addEventListener("keydown", event => event.stopPropagation());
    dialog.addEventListener("close", () => {
      players.forEach(entry => entry.synchronize());
      content.replaceChildren();
      button.focus();
    });
  });
  new MutationObserver(discover).observe(document.body, {childList: true, subtree: true});
  reducedMotion.addEventListener("change", () => {
    if (reducedMotion.matches) players.forEach(p => p.reduce());
  });
  document.addEventListener("visibilitychange", () => players.forEach(p => p.synchronize()));
  setInterval(() => {
    for (const entry of players) {
      entry.synchronize();
      if (!entry.player.isConnected) players.delete(entry);
    }
  }, 100);
  discover();
})();

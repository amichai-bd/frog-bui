"use strict";

const $ = (id) => document.getElementById(id);
const app = {
  state: null,
  lastCompletedOperation: null,
  logFilter: "all",
  selectedProgram: null,
  selectedGame: null,
  vgaFontRows: null,
  lastTerminalTextLength: 0,
  pollTimer: null,
  gamesSignature: null,
  controlsSignature: null,
  keyboardActive: false,
  heldGameKeys: new Set(),
  inputGeneration: 0,
  pendingGameKeys: 0,
  gameInputQueue: Promise.resolve(),
  lastServerError: null,
  lastGameFailure: null,
  serverUsable: false,
};
const GUI_STATE_SCHEMA = "frog.uart_gui.state.v2";

const SEGMENTS = ["a", "b", "c", "d", "e", "f", "g", "dp"];

async function request(path, options = {}) {
  const response = await fetch(path, options);
  const envelope = await response.json();
  if (!response.ok || !envelope.ok) {
    const error = envelope.error || {message: `HTTP ${response.status}`, kind: "http-error"};
    const exception = new Error(error.message);
    exception.details = error;
    throw exception;
  }
  return envelope.data;
}

async function post(path, payload = {}) {
  return request(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
}

function showToast(title, message, level = "success", timeout = 5200) {
  const toast = document.createElement("div");
  toast.className = `toast ${level}`;
  const dot = document.createElement("i");
  const copy = document.createElement("div");
  const strong = document.createElement("strong");
  strong.textContent = title;
  const span = document.createElement("span");
  span.textContent = message;
  copy.append(strong, span);
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "×";
  close.setAttribute("aria-label", "Dismiss notification");
  close.onclick = () => toast.remove();
  toast.append(dot, copy, close);
  $("toastRegion").append(toast);
  window.setTimeout(() => toast.remove(), timeout);
}

function errorToast(error, fallbackTitle = "Operation could not start") {
  const detail = error.details || {};
  showToast(fallbackTitle, `${detail.message || error.message}${detail.remediation ? ` · ${detail.remediation}` : ""}`, "error", 8500);
}

function badge(element, kind, text) {
  element.className = `badge badge-${kind}`;
  element.innerHTML = "";
  element.append(document.createElement("i"), document.createTextNode(` ${text}`));
}

function setSelectOptions(select, items, currentValue) {
  const signature = JSON.stringify(items.map((item) => [item.value, item.label]));
  if (select.dataset.signature !== signature) {
    select.innerHTML = "";
    items.forEach((item) => {
      const option = document.createElement("option");
      option.value = item.value;
      option.textContent = item.label;
      select.append(option);
    });
    select.dataset.signature = signature;
  }
  if (currentValue && items.some((item) => item.value === currentValue)) select.value = currentValue;
}

function switchTab(name) {
  if (name !== "games") deactivateGameKeyboard();
  document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.tab === name));
  document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.toggle("active", panel.dataset.panel === name));
  window.scrollTo({top: 0, behavior: "smooth"});
}

function setServerUsable(usable) {
  app.serverUsable = usable;
  document.body.classList.toggle("server-unusable", !usable);
  if (!usable) {
    app.state = null;
    deactivateGameKeyboard();
  }
}

function renderConnection(state) {
  const connection = state.connection;
  const descriptions = {
    disconnected: ["neutral", "Disconnected"],
    connecting: ["info", "Connecting"],
    connected: ["success", `${connection.port} connected`],
    error: ["error", "Connection error"],
  };
  const [kind, label] = descriptions[connection.state] || ["neutral", connection.state];
  badge($("connectionBadge"), kind, label);
  $("implementationId").textContent = connection.implementation_id == null
    ? "Not identified"
    : `0x${Number(connection.implementation_id).toString(16).padStart(8, "0")}`;
  $("connectionDetail").textContent = connection.error
    ? `${connection.error.kind}: ${connection.error.message}`
    : connection.state === "connected"
      ? `Ping acknowledged at ${connection.baud} baud via ${connection.transport_backend || connection.transport}.`
      : "Choose a port to begin.";

  const remembered = localStorage.getItem("frog-uart-port");
  const ports = state.ports.map((port) => ({value: port.device, label: `${port.device} · ${port.description}`}));
  if (!ports.length) ports.push({value: "", label: state.port_error ? "Port scan unavailable" : "No serial ports detected"});
  const selected = connection.port || remembered || ports[0].value;
  setSelectOptions($("portSelect"), ports, selected);
}

function renderCpu(state) {
  const cpu = state.cpu;
  const map = {running: ["success", "CPU running"], halted: ["warning", "CPU halted"], unknown: ["neutral", "CPU unknown"]};
  const [kind, label] = map[cpu.state] || map.unknown;
  badge($("cpuBadge"), kind, label);
  const orb = $("cpuStateLarge");
  orb.className = `state-orb ${cpu.state}`;
  orb.querySelector("strong").textContent = cpu.state[0].toUpperCase() + cpu.state.slice(1);
  orb.querySelector("span").textContent = cpu.basis;
  $("cpuBasis").textContent = cpu.basis;
}

function renderOperation(state) {
  const operation = state.operation;
  const banner = $("operationBanner");
  if (!operation || operation.status !== "running") {
    banner.classList.add("hidden");
    badge($("operationBadge"), "neutral", "Idle");
  } else {
    banner.classList.remove("hidden");
    badge($("operationBadge"), "info", "Operation running");
    $("operationTitle").textContent = operation.title;
    $("operationPhase").textContent = operation.progress.phase || operation.progress.detail || "Working…";
    const percent = Number(operation.progress.percent || 0);
    $("operationProgress").style.width = `${Math.max(3, percent)}%`;
    $("operationPercent").textContent = percent ? `${percent.toFixed(percent % 1 ? 1 : 0)}%` : "•••";
  }

  if (operation && operation.status !== "running" && operation.id !== app.lastCompletedOperation) {
    app.lastCompletedOperation = operation.id;
    if (operation.status === "passed") {
      if (operation.category !== "game-input") showToast("Operation complete", operation.title);
      if (operation.category === "memory" && operation.result) renderReadResult(operation.result.data);
      if (operation.category === "board-write") window.setTimeout(() => startAction("/api/board/refresh", {}, false), 120);
    } else {
      const error = operation.error || {};
      let message = `${error.kind || "error"}: ${error.message || "Operation failed."}`;
      const context = error.context;
      if (context && context.phase) message += ` · Phase: ${context.phase}`;
      if (context && context.region) message += ` · ${String(context.region).toUpperCase()} word ${context.word}/${context.region_total}`;
      if (error.automatic_retry === false) message += " · No automatic retry was performed.";
      if (error.remediation) message += ` · ${error.remediation}`;
      showToast(operation.title, message, "error", 10000);
      if (operation.category === "game") app.lastGameFailure = {title: operation.title, ...error};
      else if (operation.category !== "game-input") switchTab("logs");
    }
    if (operation.category !== "game-input") {
      post("/api/operation/clear").catch(() => {});
    }
  }
}

function createSevenSegment(digit) {
  const display = document.createElement("div");
  display.className = "seven-seg";
  display.title = `HEX${digit}: active-low raw segment bits; click a segment to toggle`;
  SEGMENTS.forEach((name, bit) => {
    const segment = document.createElement("i");
    segment.className = `segment ${name}`;
    segment.dataset.bit = String(bit);
    segment.onclick = () => toggleHexSegment(digit, bit);
    display.append(segment);
  });
  return display;
}

function initializeBoardWidgets() {
  for (let digit = 5; digit >= 0; digit -= 1) $("hexDisplays").append(createSevenSegment(digit));
  for (let bit = 9; bit >= 0; bit -= 1) {
    const lamp = document.createElement("div");
    lamp.className = "lamp";
    lamp.dataset.bit = String(bit);
    const button = document.createElement("button");
    button.type = "button";
    button.title = `Toggle LEDR${bit}`;
    button.onclick = () => toggleLed(bit);
    const label = document.createElement("span");
    label.textContent = String(bit);
    lamp.append(button, label);
    $("ledRow").append(lamp);

    const sw = document.createElement("div");
    sw.className = "switch";
    sw.dataset.bit = String(bit);
    const body = document.createElement("div");
    body.className = "switch-body";
    body.append(document.createElement("i"));
    const swLabel = document.createElement("span");
    swLabel.textContent = String(bit);
    sw.append(body, swLabel);
    $("switchRow").append(sw);
  }
  for (let bit = 1; bit >= 0; bit -= 1) {
    const key = document.createElement("div");
    key.className = "key";
    key.dataset.bit = String(bit);
    key.append(document.createElement("i"));
    const label = document.createElement("span");
    label.textContent = `KEY${bit}`;
    key.append(label);
    $("keyRow").append(key);
  }
}

function irgbToCss(index) {
  const intensity = (index >> 3) & 1;
  const active = intensity ? 255 : 170;
  const inactive = intensity ? 85 : 0;
  const channel = (bit) => ((index >> bit) & 1) ? active : inactive;
  return `rgb(${channel(2)}, ${channel(1)}, ${channel(0)})`;
}

function normalizeVgaCodes(vga) {
  if (Array.isArray(vga.codes) && vga.codes.length >= 2400) return vga.codes.slice(0, 2400).map((value) => Number(value) & 0xff);
  return (vga.rows || []).join("").padEnd(2400, " ").slice(0, 2400).split("").map((value) => value.charCodeAt(0) & 0xff);
}

function drawVgaSnapshot(state) {
  const canvas = $("vgaScreen");
  const context = canvas.getContext("2d");
  context.imageSmoothingEnabled = false;
  const color = Number(state.board.vga_text_color || 0);
  context.fillStyle = irgbToCss(color & 0xf);
  context.fillRect(0, 0, 640, 480);
  const fontRows = state.vga.font_rows || app.vgaFontRows;
  if (!state.vga.available || !fontRows) return;
  const codes = normalizeVgaCodes(state.vga);
  context.fillStyle = irgbToCss((color >> 4) & 0xf);
  for (let cell = 0; cell < 2400; cell += 1) {
    const code = codes[cell];
    const x = (cell - Math.floor(cell / 80) * 80) * 8;
    const y = Math.floor(cell / 80) * 16;
    const fontBase = code * 16;
    for (let glyphRow = 0; glyphRow < 16; glyphRow += 1) {
      const bits = fontRows[fontBase + glyphRow] || 0;
      for (let bit = 0; bit < 8; bit += 1) {
        if (bits & (1 << bit)) context.fillRect(x + bit, y + glyphRow, 1, 1);
      }
    }
  }
}

function renderBoard(state) {
  const board = state.board;
  $("boardUpdated").textContent = board.available && board.updated_at ? `Updated ${new Date(board.updated_at).toLocaleTimeString()}` : "Not read yet";
  document.querySelectorAll(".seven-seg").forEach((display, displayIndex) => {
    const digit = 5 - displayIndex;
    const value = Number(board.hex[digit] || 0);
    display.classList.toggle("unknown", !board.available);
    display.querySelectorAll(".segment").forEach((segment) => {
      const bit = Number(segment.dataset.bit);
      segment.classList.toggle("on", board.available && ((value >> bit) & 1) === 0);
    });
  });
  document.querySelectorAll(".lamp").forEach((item) => item.classList.toggle("on", Boolean(board.ledr & (1 << Number(item.dataset.bit)))));
  document.querySelectorAll(".switch").forEach((item) => item.classList.toggle("on", Boolean(board.switches & (1 << Number(item.dataset.bit)))));
  document.querySelectorAll(".key").forEach((item) => item.classList.toggle("pressed", Boolean(board.keys & (1 << Number(item.dataset.bit)))));
  $("vgaColorValue").textContent = `0x${Number(board.vga_text_color).toString(16).padStart(2, "0").toUpperCase()}`;
  $("vgaColorChip").style.background = irgbToCss((Number(board.vga_text_color) >> 4) & 0xf);
  if (board.available && !$("vgaColorControl").contains(document.activeElement)) {
    $("vgaForeground").value = String((Number(board.vga_text_color) >> 4) & 0xf);
    $("vgaBackground").value = String(Number(board.vga_text_color) & 0xf);
  }
  const vgaStatus = [];
  if (board.vga_status & 1) vgaStatus.push("Visible");
  if (board.vga_status & 2) vgaStatus.push("H blank");
  if (board.vga_status & 4) vgaStatus.push("V blank");
  $("vgaStatusValue").textContent = board.available ? (vgaStatus.join(" · ") || "Active scan") : "Unknown";

  drawVgaSnapshot(state);
  $("vgaPlaceholder").classList.toggle("hidden", Boolean(state.vga.available));
  if (state.vga.available && state.vga.updated_at) {
    badge(
      $("vgaSnapshotBadge"),
      "success",
      state.vga.exact_raster ? "Coherent memory snapshot" : "Best-effort live snapshot",
    );
    $("vgaSnapshotTime").textContent = `Captured ${new Date(state.vga.updated_at).toLocaleTimeString()} while CPU was ${state.vga.capture_cpu_state || "halted"}.`;
  } else {
    badge($("vgaSnapshotBadge"), "neutral", "No snapshot");
    $("vgaSnapshotTime").textContent = state.connection.state === "connected" ? "Capture the current display when ready." : "Connect to capture the display.";
  }
  badge($("liveBadge"), state.live_update.enabled ? "success" : "neutral", state.live_update.enabled ? `Running · ${state.live_update.interval_seconds}s` : "Stopped");
  $("liveToggle").textContent = state.live_update.enabled ? "Stop Live Update" : "Start Live Update";
}

function renderPrograms(state) {
  const items = state.programs.map((program) => ({
    value: program.selector,
    label: `${program.selector}${program.default_fpga_image ? " · default" : ""}${program.image_ready ? " · ready" : ""}`,
  }));
  const current = app.selectedProgram || $("programSelect").value || "frog-welcome";
  setSelectOptions($("programSelect"), items, current);
  setSelectOptions($("fpgaProgramSelect"), items, $("fpgaProgramSelect").value || current);
  setSelectOptions($("fpgaBaseSelect"), items, $("fpgaBaseSelect").value || state.game_workflow.default_base_selector);
  app.selectedProgram = $("programSelect").value;
  const selected = state.programs.find((program) => program.selector === app.selectedProgram) || state.programs[0];
  if (!selected) return;
  $("programStatus").innerHTML = "";
  const strong = document.createElement("strong");
  strong.textContent = selected.image_ready ? "Generated image ready" : "Build required";
  const source = document.createElement("span");
  source.textContent = selected.source_manifest;
  const generated = document.createElement("span");
  generated.textContent = selected.generated_manifest;
  $("programStatus").append(strong, source, generated);
  const host = state.host;
  $("hostCapabilities").textContent = `${host.platform}: Auto uses ${host.recommended_software_toolchain.toUpperCase()} · Quartus ${host.quartus_available ? `ready (${host.quartus_bin})` : "not found"}`;
}

function renderGames(state) {
  if (!state.games.some((game) => game.selector === app.selectedGame)) {
    app.selectedGame = state.game_workflow.active_game || state.games[0]?.selector;
  }
  const signature = JSON.stringify(state.games);
  if (signature !== app.gamesSignature) {
    app.gamesSignature = signature;
    $("gameCards").innerHTML = "";
    state.games.forEach((game) => {
      const card = document.createElement("article");
      card.className = "card game-card";
      card.dataset.game = game.selector;
      card.tabIndex = 0;
      card.setAttribute("aria-label", `Select ${game.title} to inspect its controls`);
      const kicker = document.createElement("span"); kicker.className = "card-kicker";
      const title = document.createElement("h3"); title.textContent = game.title;
      const description = document.createElement("p"); description.textContent = game.description;
      const controls = document.createElement("small"); controls.textContent = game.controls;
      const play = document.createElement("button"); play.className = "button button-primary game-play"; play.dataset.game = game.selector;
      play.onclick = (event) => {
        event.stopPropagation();
        app.selectedGame = game.selector;
        deactivateGameKeyboard();
        app.lastGameFailure = null;
        startAction("/api/games/play", {
          game: game.selector,
          port: $("portSelect").value,
          baud: Number($("baudSelect").value),
          timeout: Number($("timeoutInput").value),
          transport: $("transportSelect").value,
          toolchain: $("toolchainSelect").value,
        });
      };
      card.append(kicker, title, description, controls, play);
      card.onclick = () => {
        app.selectedGame = game.selector;
        deactivateGameKeyboard();
        renderGames(app.state);
        renderButtons(app.state);
      };
      card.onkeydown = (event) => {
        if (event.target !== card || (event.key !== "Enter" && event.key !== " ")) return;
        event.preventDefault();
        card.click();
      };
      $("gameCards").append(card);
    });
  }
  document.querySelectorAll(".game-card").forEach((card) => {
    const game = state.games.find((item) => item.selector === card.dataset.game);
    const active = state.game_workflow.active_game === game.selector;
    card.classList.toggle("selected", game.selector === app.selectedGame);
    card.querySelector(".card-kicker").textContent = active && state.game_workflow.ready ? "READY TO PLAY" : active ? "INSTALLED · NOT READY" : "SOFTWARE IMAGE";
    card.querySelector(".game-play").textContent = active ? `Reload ${game.title}` : `Play ${game.title}`;
  });
  const game = state.games.find((item) => item.selector === app.selectedGame);
  $("gameStatus").innerHTML = "";
  const selectedReady = state.game_workflow.ready && state.game_workflow.active_game === game?.selector;
  const strong = document.createElement("strong");
  strong.textContent = selectedReady
    ? `${game.title} is ready to play`
    : state.game_workflow.active_game
      ? `${state.game_workflow.active_game} is installed, but controls are not ready`
      : state.connection.state === "connected"
        ? "Connected: fast UART game switching is available"
        : state.game_workflow.base_ready
          ? "Compatible fitted hardware base is ready"
          : "First Play will prepare the FPGA once";
  const description = document.createElement("span"); description.textContent = game?.description || "";
  const controls = document.createElement("span"); controls.textContent = game?.controls || "";
  $("gameStatus").append(strong, description, controls);
  $("gameNextPlay").textContent = state.game_workflow.next_play;
  $("gameControlHint").textContent = game?.controls || "Select a game.";
  badge($("gameTerminalBadge"), selectedReady ? "success" : "neutral", selectedReady ? `${game.title} ready` : "Controls locked");
  renderGameControls(
    game,
    selectedReady,
    state.busy && state.operation?.category !== "game-input",
  );

  const failure = $("gameFailure");
  if (app.lastGameFailure) {
    const error = app.lastGameFailure;
    const phase = error.context?.phase ? `Failed phase: ${error.context.phase}. ` : "";
    const uncertain = error.context?.target_state_uncertain
      ? "The CPU/board state may be unknown. "
      : "";
    failure.innerHTML = "";
    const heading = document.createElement("strong");
    heading.textContent = error.title || "Game launch failed";
    const detail = document.createElement("span");
    detail.textContent = `${phase}${error.message || "Operation failed."} ${uncertain}${error.remediation || "Review Logs before trying again."} No automatic retry was performed.`;
    failure.append(heading, detail);
    failure.classList.remove("hidden");
  } else {
    failure.classList.add("hidden");
  }
}

function renderGameControls(game, ready, busy) {
  const signature = JSON.stringify(game?.buttons || []);
  if (signature !== app.controlsSignature) {
    app.controlsSignature = signature;
    $("gameControlButtons").innerHTML = "";
    (game?.buttons || []).forEach((control) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-ghost game-control";
      button.textContent = control.label;
      button.dataset.key = control.key;
      button.onclick = () => queueGameKey(control.key);
      $("gameControlButtons").append(button);
    });
  }
  const enabled = Boolean(ready && !busy);
  $("gameKeyCapture").classList.toggle("disabled", !enabled);
  $("gameKeyCapture").setAttribute("aria-disabled", String(!enabled));
  $("gameCaptureHint").textContent = enabled
    ? (app.keyboardActive ? "Laptop keyboard active. Press a supported control." : "Ready. Click this controller to activate laptop keys.")
    : "Controls remain disabled until the selected game is verified ready.";
  document.querySelectorAll(".game-control").forEach((button) => button.disabled = !enabled);
  if (!enabled) deactivateGameKeyboard();
}

function deactivateGameKeyboard(releaseKeys = true) {
  if (releaseKeys) releaseHeldGameKeys();
  else app.heldGameKeys.clear();
  app.keyboardActive = false;
  app.inputGeneration += 1;
  $("gameKeyCapture")?.classList.remove("active");
  if ($("gameCaptureHint")) {
    const workflow = app.state?.game_workflow;
    const ready = app.serverUsable
      && workflow?.ready
      && workflow.active_game === app.selectedGame;
    $("gameCaptureHint").textContent = ready
      ? "Ready. Click this controller to activate laptop keys."
      : "Controls remain disabled until the selected game is verified ready.";
  }
}

function normalizeGameKey(value) {
  if (value === " " || value === "Spacebar" || value === "Space" || value === "space") {
    return {canonical: "space", wire: "space"};
  }
  const special = {
    Enter: "enter",
    enter: "enter",
    Backspace: "backspace",
    backspace: "backspace",
  };
  if (special[value]) return {canonical: special[value], wire: special[value]};
  if (value.length === 1 && /^[a-z0-9]$/i.test(value)) {
    return {canonical: value.toLowerCase(), wire: value};
  }
  return null;
}

// FROG uses an English Set-2 keyboard. Preserve ASCII text/case; when the OS
// layout produces a non-ASCII character, use that physical English letter key.
function normalizeGameEvent(event) {
  const normalized = normalizeGameKey(event.key);
  if (normalized) return normalized;
  if (/^Key[A-Z]$/.test(event.code || "")) {
    const upper = Boolean(event.shiftKey) !== Boolean(event.getModifierState?.("CapsLock"));
    const letter = event.code.slice(3);
    return normalizeGameKey(upper ? letter : letter.toLowerCase());
  }
  return null;
}

async function waitForOperation(operationId, timeoutMs = 5000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const state = await request("/api/state");
    const operation = state.operation?.id === operationId
      ? state.operation
      : state.recent_operations.find((item) => item.id === operationId);
    if (operation && operation.status !== "running") {
      render(state);
      if (operation.category === "game-input") {
        await post("/api/operation/clear").catch(() => {});
      }
      if (operation.status === "failed") {
        const error = new Error(operation.error?.message || "Game input failed.");
        error.details = operation.error || {};
        error.alreadyRendered = true;
        throw error;
      }
      return operation;
    }
    await new Promise((resolve) => window.setTimeout(resolve, 35));
  }
  throw new Error("Timed out waiting for the acknowledged game input operation.");
}

function queueGameKey(key, action = "tap") {
  const normalized = normalizeGameKey(key);
  const workflow = app.state?.game_workflow;
  const game = app.state?.games.find((item) => item.selector === app.selectedGame);
  const ready = workflow?.ready && workflow.active_game === game?.selector;
  if (!app.serverUsable || !normalized || !ready || !game.accepted_keys.includes(normalized.canonical)) return;
  if (app.pendingGameKeys >= 12) {
    showToast("Input queue full", "Wait for the acknowledged controls already in progress. Nothing was retried.", "error");
    return;
  }
  const generation = app.inputGeneration;
  app.pendingGameKeys += 1;
  app.gameInputQueue = app.gameInputQueue.then(async () => {
    if (generation !== app.inputGeneration && action !== "release") return;
    const started = await post("/api/input/key", {key: normalized.wire, action});
    await waitForOperation(started.id);
  }).catch((error) => {
    if (generation === app.inputGeneration) {
      deactivateGameKeyboard(false);
      if (!error.alreadyRendered) errorToast(error, "Game input stopped");
    }
  }).finally(() => {
    app.pendingGameKeys = Math.max(0, app.pendingGameKeys - 1);
  });
}

function releaseHeldGameKeys() {
  Array.from(app.heldGameKeys).forEach((key) => {
    app.heldGameKeys.delete(key);
    queueGameKey(key, "release");
  });
}

function renderFpgaStatus(state) {
  const selected = state.programs.find((program) => program.selector === $("fpgaProgramSelect").value);
  const base = state.programs.find((program) => program.selector === $("fpgaBaseSelect").value);
  if (!selected) return;
  const artifact = selected.mif_reload_ready ? "MIF-reload SOF ready" : selected.full_compile_ready ? "Full-compile SOF ready" : "No selector SOF yet";
  const baseStatus = base?.full_compile_ready ? `${base.selector} fitted base ready` : `${base?.selector || "selected"} needs one Full Compile`;
  $("fpgaSelectorStatus").textContent = `${artifact} · ${baseStatus} · Quartus ${state.host.quartus_available ? "available" : "not found"}`;
}

function renderLoadProgress(state) {
  const container = $("loadProgress");
  container.innerHTML = "";
  const progress = state.operation && state.operation.category === "uart-load" ? state.operation.progress : null;
  const regions = progress && progress.regions ? progress.regions : {imem: {completed: 0, total: 0}, dmem: {completed: 0, total: 0}, vga_text: {completed: 0, total: 0}, vga_font: {completed: 0, total: 0}};
  Object.entries(regions).forEach(([name, info]) => {
    const row = document.createElement("div");
    row.className = "region-row";
    const label = document.createElement("span");
    label.textContent = name.toUpperCase();
    const track = document.createElement("div");
    track.className = "mini-track";
    const fill = document.createElement("i");
    fill.style.width = info.total ? `${(info.completed / info.total) * 100}%` : "0%";
    track.append(fill);
    const value = document.createElement("span");
    value.textContent = info.total ? `${info.completed} / ${info.total}` : "waiting";
    row.append(label, track, value);
    container.append(row);
  });
}

function renderKnownAddresses(state) {
  const options = [{value: "", label: "Choose from cfg/memory_map.yaml…"}, ...state.memory_map.known_addresses.map((item) => ({
    value: `0x${Number(item.address).toString(16).padStart(8, "0")}`,
    label: `${item.label} · 0x${Number(item.address).toString(16).padStart(8, "0")}`,
  }))];
  setSelectOptions($("knownAddress"), options, $("knownAddress").value);
}

function renderTerminal(state) {
  const terminal = state.application_input;
  badge($("terminalModeBadge"), terminal.active ? "success" : "neutral", terminal.active ? "Packet input ready" : "Connect first");
  $("terminalCounters").textContent = `${terminal.sent_bytes} character(s) sent · CPU output is VGA-backed`;
  const output = terminal.text || (terminal.active ? "No keyboard input sent in this session." : "Connect and ping before sending keyboard input.");
  const shouldScroll = $("terminalOutput").scrollHeight - $("terminalOutput").scrollTop - $("terminalOutput").clientHeight < 45;
  $("terminalOutput").textContent = output;
  if (shouldScroll || output.length > app.lastTerminalTextLength) $("terminalOutput").scrollTop = $("terminalOutput").scrollHeight;
  app.lastTerminalTextLength = output.length;
}

function renderLogs(state) {
  const recent = $("recentOperations");
  recent.innerHTML = "";
  if (!state.recent_operations.length) recent.innerHTML = '<div class="empty-state">No completed operations yet.</div>';
  state.recent_operations.forEach((operation) => {
    const item = document.createElement("div");
    item.className = `recent-item ${operation.status}`;
    const dot = document.createElement("i");
    const copy = document.createElement("div");
    const strong = document.createElement("strong");
    strong.textContent = operation.title;
    const status = document.createElement("span");
    status.textContent = operation.status === "passed" ? "Completed" : operation.error?.kind || "Failed";
    copy.append(strong, status);
    const time = document.createElement("time");
    time.textContent = operation.finished_at ? new Date(operation.finished_at).toLocaleTimeString() : "";
    item.append(dot, copy, time);
    recent.append(item);
  });

  const logs = state.logs.filter((entry) => app.logFilter === "all" || entry.level === app.logFilter || entry.category === app.logFilter);
  $("logCount").textContent = `${logs.length} entr${logs.length === 1 ? "y" : "ies"}`;
  $("logList").innerHTML = "";
  if (!logs.length) $("logList").innerHTML = '<div class="empty-state">No log entries match this filter.</div>';
  logs.forEach((entry) => {
    const row = document.createElement("div");
    row.className = `log-entry ${entry.level}`;
    const time = document.createElement("time");
    time.textContent = new Date(entry.timestamp).toLocaleTimeString();
    const category = document.createElement("b");
    category.textContent = entry.category;
    const message = document.createElement("span");
    message.textContent = entry.message;
    row.append(time, category, message);
    $("logList").append(row);
  });
  const errors = state.logs.filter((entry) => entry.level === "error").length;
  $("errorCount").textContent = String(errors);
  $("errorCount").classList.toggle("hidden", errors === 0);
}

function renderButtons(state) {
  const busy = state.busy;
  const connected = state.connection.state === "connected";
  const halted = state.cpu.state === "halted";
  const imageReady = state.programs.find((program) => program.selector === $("programSelect").value)?.image_ready;
  const fpgaProgram = state.programs.find((program) => program.selector === $("fpgaProgramSelect").value);
  const fpgaBase = state.programs.find((program) => program.selector === $("fpgaBaseSelect").value);

  $("portSelect").disabled = busy || connected;
  $("baudSelect").disabled = busy || connected;
  $("transportSelect").disabled = busy || connected;
  $("timeoutInput").disabled = busy || connected;
  $("refreshPorts").disabled = busy || connected;
  $("connectButton").disabled = busy || connected || !$("portSelect").value;
  $("pingButton").disabled = busy || !connected;
  $("disconnectButton").disabled = busy || (!connected && state.connection.state !== "error");
  ["haltCpu", "haltFromBoard", "resetPc", "resumeCpu"].forEach((id) => $(id).disabled = busy || !connected);
  ["readMemory", "writeMemory"].forEach((id) => $(id).disabled = busy || !connected || !halted);
  $("resetPc").disabled = busy || !connected || !halted;
  $("refreshBoard").disabled = busy || !connected;
  $("refreshVga").disabled = busy || !connected;
  $("liveToggle").disabled = (!state.live_update.enabled && (busy || !connected || !halted));
  $("liveInterval").disabled = state.live_update.enabled || busy;
  $("buildSoftware").disabled = busy;
  $("loadImage").disabled = busy || !connected || !imageReady;
  $("fullCompile").disabled = busy || !state.host.quartus_available;
  $("mifReload").disabled = busy || !state.host.quartus_available || !fpgaBase?.full_compile_ready;
  $("programFpga").disabled = busy || !state.host.quartus_available || !fpgaProgram?.program_ready;
  $("terminalInput").disabled = !connected || busy;
  $("terminalForm").querySelector("button").disabled = !connected || busy;
  document.querySelectorAll(".game-play").forEach((button) => {
    button.disabled = busy || (!connected && (!state.host.quartus_available || !$("portSelect").value));
  });
  $("setHex").disabled = busy || !connected;
  $("setVgaColor").disabled = busy || !connected;
  document.querySelectorAll(".lamp button, .seven-seg .segment").forEach((element) => {
    element.style.pointerEvents = connected && !busy ? "auto" : "none";
  });
}

function renderReadResult(value) {
  const unsigned = Number(value) >>> 0;
  const result = $("readResult");
  result.classList.remove("empty");
  result.querySelector("strong").textContent = `0x${unsigned.toString(16).padStart(8, "0").toUpperCase()}`;
  result.querySelector("small").textContent = `${unsigned} · 0b${unsigned.toString(2).padStart(32, "0")}`;
}

function render(state) {
  app.state = state;
  renderConnection(state);
  renderCpu(state);
  renderOperation(state);
  renderBoard(state);
  renderPrograms(state);
  renderGames(state);
  renderFpgaStatus(state);
  renderLoadProgress(state);
  renderKnownAddresses(state);
  renderTerminal(state);
  renderLogs(state);
  renderButtons(state);
}

async function refreshState() {
  try {
    const state = await request("/api/state");
    if (state.schema !== GUI_STATE_SCHEMA) {
      const error = new Error(`GUI/frontend contract mismatch: expected ${GUI_STATE_SCHEMA}, received ${state.schema || "no schema"}.`);
      error.details = {
        kind: "gui-contract-mismatch",
        message: error.message,
        remediation: "Stop every old GUI server, relaunch this worktree's cfg/bin/frog-uart-gui.cmd, then refresh the browser.",
      };
      throw error;
    }
    if (!app.vgaFontRows) {
      app.vgaFontRows = (await request("/api/vga/font")).rows;
    }
    app.lastServerError = null;
    setServerUsable(true);
    render(state);
  } catch (error) {
    setServerUsable(false);
    badge($("connectionBadge"), "error", error.details?.kind === "gui-contract-mismatch" ? "GUI version mismatch" : "GUI server unavailable");
    const signature = `${error.details?.kind || "error"}:${error.message}`;
    if (signature !== app.lastServerError) {
      app.lastServerError = signature;
      errorToast(error, "Local GUI connection problem");
    }
  }
}

async function startAction(path, payload = {}, notifyFailure = true) {
  if (!app.serverUsable) {
    if (notifyFailure) {
      showToast(
        "GUI server unavailable",
        "Controls are locked until a valid FROG GUI server responds.",
        "error",
      );
    }
    return false;
  }
  try {
    await post(path, payload);
    await refreshState();
    return true;
  } catch (error) {
    if (notifyFailure) errorToast(error);
    return false;
  }
}

function parseNumeric(value) {
  const text = String(value).trim().toLowerCase();
  if (!text) throw new Error("A numeric value is required.");
  let parsed;
  if (text.startsWith("0x")) parsed = Number.parseInt(text.slice(2), 16);
  else if (text.startsWith("0b")) parsed = Number.parseInt(text.slice(2), 2);
  else parsed = Number.parseInt(text, 10);
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > 0xffffffff) throw new Error(`Invalid 32-bit value: ${value}`);
  return parsed >>> 0;
}

async function toggleLed(bit) {
  if (!app.state) return;
  await startAction("/api/board/write", {register: "ledr", value: Number(app.state.board.ledr) ^ (1 << bit)});
}

async function toggleHexSegment(digit, bit) {
  if (!app.state) return;
  const value = Number(app.state.board.hex[digit]) ^ (1 << bit);
  await startAction("/api/board/write", {register: `hex${digit}`, value});
}

function bindEvents() {
  document.querySelectorAll(".nav-item").forEach((item) => item.onclick = () => switchTab(item.dataset.tab));
  $("refreshPorts").onclick = () => startAction("/api/ports/refresh");
  $("portSelect").onchange = () => localStorage.setItem("frog-uart-port", $("portSelect").value);
  $("connectButton").onclick = async () => {
    localStorage.setItem("frog-uart-port", $("portSelect").value);
    await startAction("/api/connect", {port: $("portSelect").value, baud: Number($("baudSelect").value), timeout: Number($("timeoutInput").value), transport: $("transportSelect").value});
  };
  $("pingButton").onclick = () => startAction("/api/ping");
  $("disconnectButton").onclick = () => startAction("/api/disconnect");
  $("haltCpu").onclick = $("haltFromBoard").onclick = () => startAction("/api/cpu", {command: "halt"});
  $("resetPc").onclick = () => startAction("/api/cpu", {command: "reset-pc"});
  $("resumeCpu").onclick = () => startAction("/api/cpu", {command: "resume"});
  $("refreshBoard").onclick = () => startAction("/api/board/refresh");
  $("refreshVga").onclick = () => startAction("/api/vga/refresh");
  $("liveToggle").onclick = () => app.state?.live_update.enabled
    ? startAction("/api/live/stop")
    : startAction("/api/live/start", {interval: Number($("liveInterval").value)});
  $("programSelect").onchange = () => { app.selectedProgram = $("programSelect").value; renderPrograms(app.state); renderButtons(app.state); };
  $("buildSoftware").onclick = () => startAction("/api/program/build", {selector: $("programSelect").value, toolchain: $("toolchainSelect").value});
  $("loadImage").onclick = () => startAction("/api/program/load", {selector: $("programSelect").value});
  $("knownAddress").onchange = () => {
    if ($("knownAddress").value) {
      $("readAddress").value = $("knownAddress").value;
      $("writeAddress").value = $("knownAddress").value;
    }
  };
  $("readMemory").onclick = () => {
    try { startAction("/api/memory/read", {address: parseNumeric($("readAddress").value), byte_enable: parseNumeric($("readByteEnable").value)}); }
    catch (error) { errorToast(error); }
  };
  $("writeMemory").onclick = () => {
    try { startAction("/api/memory/write", {address: parseNumeric($("writeAddress").value), data: parseNumeric($("writeData").value), byte_enable: parseNumeric($("writeByteEnable").value)}); }
    catch (error) { errorToast(error); }
  };
  $("fullCompile").onclick = () => startAction("/api/fpga/full", {selector: $("fpgaProgramSelect").value, toolchain: $("toolchainSelect").value});
  $("mifReload").onclick = () => startAction("/api/fpga/reload", {selector: $("fpgaProgramSelect").value, base_selector: $("fpgaBaseSelect").value, toolchain: $("toolchainSelect").value});
  $("programFpga").onclick = () => startAction("/api/fpga/program", {selector: $("fpgaProgramSelect").value, base_selector: $("fpgaBaseSelect").value});
  $("fpgaProgramSelect").onchange = () => { renderFpgaStatus(app.state); renderButtons(app.state); };
  $("fpgaBaseSelect").onchange = () => { renderFpgaStatus(app.state); renderButtons(app.state); };
  $("gameOpenTerminal").onclick = () => switchTab("terminal");
  const activateGameKeyboard = () => {
    const workflow = app.state?.game_workflow;
    if (app.serverUsable && workflow?.ready && workflow.active_game === app.selectedGame && !app.state.busy) {
      app.keyboardActive = true;
      $("gameKeyCapture").classList.add("active");
      $("gameCaptureHint").textContent = "Laptop keyboard active. Press a supported control.";
    }
  };
  $("gameKeyCapture").onfocus = activateGameKeyboard;
  $("gameKeyCapture").onclick = activateGameKeyboard;
  $("gameKeyCapture").onblur = () => {
    deactivateGameKeyboard();
  };
  $("gameKeyCapture").onkeydown = (event) => {
    if (!app.keyboardActive || event.repeat || event.isComposing || event.ctrlKey || event.altKey || event.metaKey) return;
    const normalized = normalizeGameEvent(event);
    const game = app.state?.games.find((item) => item.selector === app.selectedGame);
    if (!normalized || !game?.accepted_keys.includes(normalized.canonical)) return;
    event.preventDefault();
    if (game.selector === "tetris-game" && normalized.canonical === "s") {
      app.heldGameKeys.add(normalized.canonical);
      queueGameKey(normalized.wire, "press");
    } else {
      queueGameKey(normalized.wire);
    }
  };
  $("gameKeyCapture").onkeyup = (event) => {
    const normalized = normalizeGameEvent(event);
    if (!normalized || !app.heldGameKeys.has(normalized.canonical)) return;
    event.preventDefault();
    app.heldGameKeys.delete(normalized.canonical);
    queueGameKey(normalized.wire, "release");
  };
  $("setHex").onclick = () => {
    const patterns = [0x40,0x79,0x24,0x30,0x19,0x12,0x02,0x78,0x00,0x10,0x08,0x03,0x46,0x21,0x06,0x0e];
    const selected = $("hexValue").value;
    const value = selected === "blank" ? 0x7f : patterns[Number(selected)];
    startAction("/api/board/write", {register: `hex${$("hexDigit").value}`, value});
  };
  $("setVgaColor").onclick = () => {
    const value = (Number($("vgaForeground").value) << 4) | Number($("vgaBackground").value);
    startAction("/api/board/write", {register: "vga_text_color", value});
  };
  $("clearTerminal").onclick = () => startAction("/api/input/clear");
  $("terminalForm").onsubmit = async (event) => {
    event.preventDefault();
    const text = $("terminalInput").value;
    if (!text || !app.serverUsable) return;
    try {
      const started = await post("/api/input/text", {text: `${text}\r`});
      await waitForOperation(started.id, 30000);
      $("terminalInput").value = "";
    } catch (error) {
      if (!error.alreadyRendered) errorToast(error, "Application input failed");
    }
  };
  $("clearLogs").onclick = () => startAction("/api/logs/clear");
  $("copyDiagnostics").onclick = async () => {
    try {
      const diagnostics = await request("/api/diagnostics");
      await navigator.clipboard.writeText(JSON.stringify(diagnostics, null, 2));
      showToast("Diagnostics copied", "Connection, operation, safety, memory-map, and structured log details are on the clipboard.");
    } catch (error) { errorToast(error, "Could not copy diagnostics"); }
  };
  document.querySelectorAll(".filter").forEach((button) => button.onclick = () => {
    app.logFilter = button.dataset.filter;
    document.querySelectorAll(".filter").forEach((item) => item.classList.toggle("active", item === button));
    renderLogs(app.state);
  });
}

async function startup() {
  initializeBoardWidgets();
  bindEvents();
  setServerUsable(false);
  refreshState();
  app.pollTimer = window.setInterval(refreshState, 600);
}

startup().catch((error) => errorToast(error, "Control Center failed to start"));

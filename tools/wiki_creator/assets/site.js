(() => {
  const root = document.documentElement;
  const themeButton = document.getElementById("theme-toggle");
  const sidebarButton = document.querySelector(".sidebar-toggle");
  const sidebar = document.getElementById("sidebar");
  const atlasViewer = document.querySelector("[data-atlas-viewer]");
  const atlasExpand = document.getElementById("atlas-expand");
  const atlasExit = document.getElementById("atlas-exit");
  let atlasReturnFocus = null;
  const stored = localStorage.getItem("frog-theme");
  const preferred = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

  function setTheme(theme) {
    root.dataset.theme = theme;
    localStorage.setItem("frog-theme", theme);
    if (themeButton) themeButton.textContent = theme === "dark" ? "Light" : "Dark";
  }

  setTheme(stored || preferred);
  themeButton?.addEventListener("click", () => {
    setTheme(root.dataset.theme === "dark" ? "light" : "dark");
    if (document.querySelector(".mermaid")) window.location.reload();
  });
  sidebarButton?.addEventListener("click", () => {
    const open = sidebar?.classList.toggle("open") || false;
    sidebarButton.setAttribute("aria-expanded", String(open));
  });

  function setAtlasExpanded(expanded) {
    if (!atlasViewer || !atlasExpand || !atlasExit) return;
    atlasViewer.classList.toggle("is-expanded", expanded);
    document.body.classList.toggle("atlas-view-open", expanded);
    atlasExpand.setAttribute("aria-expanded", String(expanded));
    atlasViewer.setAttribute("role", expanded ? "dialog" : "region");
    if (expanded) {
      atlasViewer.setAttribute("aria-modal", "true");
      atlasReturnFocus = document.activeElement;
      atlasExit.hidden = false;
      atlasExit.focus();
    } else {
      atlasViewer.removeAttribute("aria-modal");
      atlasExit.hidden = true;
      atlasReturnFocus?.focus();
      atlasReturnFocus = null;
    }
  }

  atlasExpand?.addEventListener("click", () => setAtlasExpanded(true));
  atlasExit?.addEventListener("click", () => setAtlasExpanded(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && atlasViewer?.classList.contains("is-expanded")) {
      setAtlasExpanded(false);
    }
  });
})();

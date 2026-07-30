(() => {
  const root = document.documentElement;
  const themeButton = document.getElementById("theme-toggle");
  const sidebarButton = document.querySelector(".sidebar-toggle");
  const sidebar = document.getElementById("sidebar");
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
})();

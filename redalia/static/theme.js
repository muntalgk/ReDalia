"use strict";

// Runs before the page is drawn, so that it never flashes in the wrong colours.
// Until the visitor chooses, the page follows the system.
(() => {
  const system = matchMedia("(prefers-color-scheme: dark)");
  const saved = () => {
    try {
      return localStorage.getItem("theme");
    } catch {
      return null; // storage is blocked: the choice lasts until the page is closed
    }
  };
  const show = (theme) => (document.documentElement.dataset.theme = theme);
  const follow = () => show(saved() ?? (system.matches ? "dark" : "light"));
  follow();
  system.addEventListener("change", follow);
  window.toggleTheme = () => {
    const theme = show(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    try {
      localStorage.setItem("theme", theme);
    } catch {
      // see above
    }
  };
})();

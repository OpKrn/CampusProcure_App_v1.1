/* CampusProcure — UI behaviour. No dependencies. */
(function () {
  "use strict";

  var root = document.documentElement;

  /* ---------------------------------------------------------- theme */
  function applyTheme(mode) {
    root.classList.toggle("dark", mode === "dark");
    try { localStorage.setItem("cp-theme", mode); } catch (e) {}
    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) {
      btn.setAttribute("aria-label", mode === "dark" ? "Switch to light theme" : "Switch to dark theme");
      btn.title = mode === "dark" ? "Light theme" : "Dark theme";
    }
  }
  var saved = null;
  try { saved = localStorage.getItem("cp-theme"); } catch (e) {}
  var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(saved || (prefersDark ? "dark" : "light"));

  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-theme-toggle]");
    if (t) {
      e.preventDefault();
      applyTheme(root.classList.contains("dark") ? "light" : "dark");
      return;
    }
    var m = e.target.closest("[data-mono-toggle]");
    if (m) {
      e.preventDefault();
      root.classList.toggle("mono");
      try { localStorage.setItem("cp-mono", root.classList.contains("mono") ? "1" : "0"); } catch (err) {}
      return;
    }
  });
  try {
    if (localStorage.getItem("cp-mono") === "1") root.classList.add("mono");
  } catch (e) {}

  /* ---------------------------------------------------------- sidebar */
  var sidebar = document.querySelector(".sidebar");
  var scrim = document.querySelector(".scrim");
  function setSidebar(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("open", open);
    if (scrim) scrim.classList.toggle("show", open);
    document.body.style.overflow = open && window.innerWidth <= 860 ? "hidden" : "";
  }
  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-menu]")) { e.preventDefault(); setSidebar(true); return; }
    if (e.target.closest("[data-menu-close]") || e.target === scrim) { setSidebar(false); }
  });
  if (sidebar) {
    sidebar.addEventListener("click", function (e) {
      if (e.target.closest(".nav-item") && window.innerWidth <= 860) setSidebar(false);
    });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") setSidebar(false);
  });

  /* ---------------------------------------------------------- toasts */
  function dismiss(el) {
    el.style.transition = "opacity .18s, transform .18s";
    el.style.opacity = "0";
    el.style.transform = "translateY(6px)";
    setTimeout(function () { el.remove(); }, 190);
  }
  document.querySelectorAll(".toast").forEach(function (t, i) {
    setTimeout(function () { dismiss(t); }, 5200 + i * 350);
  });
  document.addEventListener("click", function (e) {
    var c = e.target.closest(".toast .close");
    if (c) dismiss(c.closest(".toast"));
  });

  /* ---------------------------------------------------------- confirm */
  document.addEventListener("submit", function (e) {
    var f = e.target;
    var msg = f.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) e.preventDefault();
  });

  /* ---------------------------------------------------------- table filter */
  document.querySelectorAll("[data-filter]").forEach(function (input) {
    var table = document.querySelector(input.getAttribute("data-filter"));
    if (!table) return;
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      table.querySelectorAll("tbody tr").forEach(function (tr) {
        tr.style.display = !q || tr.textContent.toLowerCase().indexOf(q) > -1 ? "" : "none";
      });
      var empty = document.querySelector(input.getAttribute("data-empty") || "");
      if (empty) empty.hidden = !!table.querySelector("tbody tr:not([style*='display: none'])");
    });
  });

  /* ---------------------------------------------------------- row link */
  document.querySelectorAll("tr[data-href]").forEach(function (tr) {
    tr.classList.add("row-link");
    tr.addEventListener("click", function (e) {
      if (e.target.closest("a, button, form, input")) return;
      window.location = tr.getAttribute("data-href");
    });
  });

  /* ---------------------------------------------------------- money */
  function inr(n) { return "\u20b9" + Number(n).toLocaleString("en-IN"); }
  document.querySelectorAll("[data-money]").forEach(function (el) {
    var v = el.getAttribute("data-money");
    if (v !== "" && !isNaN(Number(v))) el.textContent = inr(v);
  });

  /* ---------------------------------------------------------- progress */
  document.querySelectorAll("[data-meter]").forEach(function (el) {
    var pct = Math.max(0, Math.min(100, Number(el.getAttribute("data-meter")) || 0));
    el.style.width = pct + "%";
    if (pct >= 90) el.parentElement.classList.add("danger");
    else if (pct >= 70) el.parentElement.classList.add("warn");
  });

  /* ---------------------------------------------------------- PWA */
  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () { /* offline cache is optional */ });
    });
  }
})();

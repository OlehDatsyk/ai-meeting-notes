/*
 * app.js - shared utilities used across every page:
 * theme (dark/light) persistence, toast notifications, and a small
 * fetch wrapper for talking to the REST API.
 */

const AppUtils = (() => {
  const THEME_KEY = "ai-meeting-notes-theme";

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    // Dark ("Control Room") is the brand default; light is opt-in.
    const theme = saved || "dark";
    document.documentElement.setAttribute("data-theme", theme);
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(THEME_KEY, next);
  }

  function ensureToastRegion() {
    let region = document.getElementById("toast-region");
    if (!region) {
      region = document.createElement("div");
      region.id = "toast-region";
      region.setAttribute("aria-live", "polite");
      document.body.appendChild(region);
    }
    return region;
  }

  function toast(message, type = "default", duration = 4000) {
    const region = ensureToastRegion();
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    region.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.2s ease";
      setTimeout(() => el.remove(), 200);
    }, duration);
  }

  async function api(path, options = {}) {
    const opts = { ...options };
    opts.headers = opts.headers || {};
    if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers["Content-Type"] = "application/json";
    } else if (opts.body && !(opts.body instanceof FormData) && typeof opts.body === "string") {
      opts.headers["Content-Type"] = "application/json";
    }

    const res = await fetch(path, opts);
    let data = null;
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await res.json().catch(() => null);
    }

    if (!res.ok) {
      const detail = (data && data.detail) ? data.detail : `Request failed (${res.status})`;
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return data;
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function timeAgo(isoString) {
    const date = new Date(isoString);
    const seconds = Math.floor((new Date() - date) / 1000);
    const intervals = [
      ["year", 31536000], ["month", 2592000], ["day", 86400],
      ["hour", 3600], ["minute", 60],
    ];
    for (const [label, secs] of intervals) {
      const count = Math.floor(seconds / secs);
      if (count >= 1) return `${count} ${label}${count > 1 ? "s" : ""} ago`;
    }
    return "just now";
  }

  function priorityBadgeClass(priority) {
    switch ((priority || "").toLowerCase()) {
      case "low": return "badge-blue";
      case "high": return "badge-coral";
      case "critical": return "badge-coral";
      default: return "badge-amber";
    }
  }

  // ---- Topbar / marketing nav scroll shadow ----
  function initScrollShadow() {
    const bars = document.querySelectorAll(".topbar, .nav-marketing");
    if (!bars.length) return;
    const onScroll = () => {
      const scrolled = window.scrollY > 4;
      bars.forEach(bar => bar.classList.toggle("is-scrolled", scrolled));
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // ---- Scroll reveal (IntersectionObserver) ----
  function initScrollReveal() {
    const targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;
    if (!("IntersectionObserver" in window)) {
      targets.forEach(el => el.classList.add("visible"));
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add("visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    targets.forEach(el => observer.observe(el));
  }

  // ---- Animated number counters for stat cards ----
  function initCounters() {
    const targets = document.querySelectorAll("[data-count]");
    if (!targets.length) return;

    const animate = (el) => {
      const end = parseFloat(el.dataset.count);
      if (isNaN(end)) return;
      const suffix = el.dataset.countSuffix || "";
      const duration = 900;
      const start = performance.now();
      const from = 0;
      function tick(now) {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const value = Math.round(from + (end - from) * eased);
        el.textContent = value + suffix;
        if (progress < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    };

    if (!("IntersectionObserver" in window)) {
      targets.forEach(animate);
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          animate(entry.target);
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.4 });
    targets.forEach(el => observer.observe(el));
  }

  // ---- Button ripple micro-interaction ----
  function initRipple() {
    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".btn");
      if (!btn) return;
      const rect = btn.getBoundingClientRect();
      const size = Math.max(rect.width, rect.height);
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.width = ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 600);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const toggleBtn = document.querySelector("[data-theme-toggle]");
    if (toggleBtn) toggleBtn.addEventListener("click", toggleTheme);
    initScrollShadow();
    initScrollReveal();
    initCounters();
    initRipple();
  });

  initTheme();

  return { toggleTheme, toast, api, escapeHtml, timeAgo, priorityBadgeClass };
})();

// Dashboard shell: hash router, umumiy holat, bot holati banneri

import { api } from "./api.js";
import { destroyCharts } from "./charts.js";
import { renderOverview } from "./pages/overview.js";
import { renderSessions } from "./pages/sessions.js";
import { renderSettings } from "./pages/settings.js";
import { renderStudents } from "./pages/students.js";
import { closeOverlay, emptyState, fill, h, refreshIcons } from "./ui.js";

const ROUTES = {
  overview: renderOverview,
  students: renderStudents,
  sessions: renderSessions,
  settings: renderSettings,
};
const page = document.getElementById("page");
const mobileNav = document.getElementById("mobile-nav");

const ctx = {
  state: { groupId: null, days: 30, pendingStudent: null },
  groups: [],
  async reloadGroups() {
    ctx.groups = await api("/api/groups");
  },
  rerender: (options) => render(options),
};

function parseHash() {
  const [section, param] = window.location.hash.replace(/^#/, "").split("/");
  return { section: ROUTES[section] ? section : "overview", param };
}

function markNav(section) {
  for (const link of document.querySelectorAll(".nav-item")) {
    if (link.dataset.section === section) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  mobileNav.value = section;
}

async function render(options = {}) {
  const { section, param } = parseHash();
  markNav(section);
  destroyCharts();
  try {
    await ROUTES[section](page, ctx, param);
  } catch (error) {
    fill(
      page,
      emptyState({
        iconName: "circle-alert",
        tone: "var(--danger)",
        title: "Ma'lumotni yuklab bölmadi",
        text: error.message,
        action: h("button", { class: "btn btn-primary", onclick: () => render() }, "Qayta urinib köriş"),
      }),
    );
    refreshIcons();
  }
  if (options.keepFocus) {
    const input = page.querySelector(`[data-focus-key="${options.keepFocus}"]`);
    input?.focus();
    input?.setSelectionRange?.(input.value.length, input.value.length);
  }
}

async function showBotBanner() {
  const banner = document.getElementById("banner");
  try {
    const health = await api("/api/health");
    if (health.bot !== "error") return fill(banner);
    fill(
      banner,
      h(
        "div",
        { class: "banner", role: "status" },
        h("i", { "data-lucide": "triangle-alert", class: "i20", style: "color: var(--warning)" }),
        h("span", {}, `Telegram bot işlamayapti: ${health.bot_error ?? "noma'lum xato"}`),
      ),
    );
  } catch {
    fill(banner, h("div", { class: "banner", role: "alert" }, "Server bilan aloqa yöq."));
  }
  refreshIcons();
}

mobileNav.addEventListener("change", () => {
  window.location.hash = `#${mobileNav.value}`;
});
window.addEventListener("hashchange", () => {
  closeOverlay();
  render();
});

async function start() {
  refreshIcons();
  try {
    await ctx.reloadGroups();
  } catch {
    ctx.groups = [];
  }
  await Promise.all([render(), showBotBanner()]);
}

// CDN skriptlari (Chart.js, Lucide) "defer" bilan yuklanadi va module'dan oldin bajariladi
start();

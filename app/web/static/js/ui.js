// UI yordamçilari: DOM yaratiş (faqat textContent — XSS'dan himoya), formatlar, overlay'lar

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Element yaratadi.
 * @param {string} tag Teg nomi.
 * @param {Record<string, any>} [props] class, on*, aria-*, data-* va boşqa atributlar.
 * @param {...any} children Matn, element yoki massiv (null taşlab yuboriladi).
 * @returns {HTMLElement}
 */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value !== null && value !== undefined && value !== false) setProp(node, key, value);
  }
  appendChildren(node, children);
  return node;
}

function setStyle(node, styles) {
  for (const [name, value] of Object.entries(styles)) {
    // marginTop → margin-top; --tone kabi özgaruvçilar özgarmaydi
    const cssName = name.startsWith("--") ? name : name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
    node.style.setProperty(cssName, value);
  }
}

function setProp(node, key, value) {
  if (key.startsWith("on") && typeof value === "function") {
    node.addEventListener(key.slice(2).toLowerCase(), value);
  } else if (key === "class") {
    node.className = value;
  } else if (key === "style" && typeof value === "object") {
    setStyle(node, value);
  } else if (key in node && typeof value !== "string") {
    node[key] = value;
  } else {
    node.setAttribute(key, value === true ? "" : String(value));
  }
}

function appendChildren(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

/** Elementning içini almaştiradi (massiv va null'larni h() kabi qabul qiladi). */
export function fill(node, ...children) {
  node.replaceChildren();
  appendChildren(node, children);
}

/** Lucide ikonkasi (keyin refreshIcons() SVG'ga aylantiradi). */
export function icon(name, size = 20) {
  return h("i", { "data-lucide": name, class: `i${size}`, "aria-hidden": "true" });
}

/** Sahifadagi <i data-lucide> larni SVG'ga aylantiradi. */
export function refreshIcons() {
  if (window.lucide) window.lucide.createIcons({ attrs: { "stroke-width": 2 } });
}

/** Ballni körsatiş: 7.25 → "7.3", null → "—". */
export function fmtScore(value) {
  return value === null || value === undefined ? "—" : Number(value).toFixed(1);
}

/** Uluş → foiz: 0.756 → "76%". */
export function fmtPercent(value) {
  return value === null || value === undefined ? "—" : `${Math.round(value * 100)}%`;
}

/** Butun son, minglik probel bilan: 12345 → "12 345". */
export function fmtNumber(value) {
  return String(Math.round(value ?? 0)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** ISO vaqt → "15.12.2026 09:30" (mahalliy vaqt). */
export function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Sonni 0 dan qiymatgaça sanaydi (600ms, ease-out). */
export function countUp(node, value, format) {
  if (value === null || value === undefined || reducedMotion()) {
    node.textContent = format(value);
    return;
  }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - start) / 600);
    const eased = 1 - (1 - t) ** 3;
    node.textContent = format(value * eased);
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/** Status belgisi (rangli nuqta bilan). */
export function badge(text, tone = "var(--text-muted)") {
  return h("span", { class: "badge", style: { "--tone": tone } }, text);
}

/** Böş holat: ikonka, taklif qiluvçi sarlavha, bitta qator, ixtiyoriy amal. */
export function emptyState({ iconName, tone, title, text, action }) {
  return h(
    "div",
    { class: "empty" },
    h("div", { class: "tile-icon", style: { "--tone": tone ?? "var(--link)" } }, icon(iconName, 24)),
    h("h3", {}, title),
    text ? h("p", {}, text) : null,
    action ?? null,
  );
}

/** Kontent şaklidagi skeleton. */
export function skeleton(height = 18, width = "100%") {
  return h("div", { class: "skeleton", style: { height: `${height}px`, width } });
}

/** Toast: 5 soniyadan keyin yöqoladi (xatolar qoladi). */
export function toast(title, text = "", kind = "success") {
  const tones = { success: "var(--success)", error: "var(--danger)", info: "var(--link)" };
  const icons = { success: "circle-check", error: "circle-alert", info: "info" };
  const close = h("button", { class: "btn btn-ghost btn-sm icon-btn", "aria-label": "Yopiş" }, icon("x", 16));
  const node = h(
    "div",
    { class: "toast", role: kind === "error" ? "alert" : "status" },
    h("span", { style: { color: tones[kind] } }, icon(icons[kind], 20)),
    h("div", { style: { flex: "1" } }, h("strong", {}, title), text ? h("p", {}, text) : null),
    close,
  );
  close.addEventListener("click", () => node.remove());
  document.getElementById("toasts").append(node);
  refreshIcons();
  if (kind !== "error") setTimeout(() => node.remove(), 5000);
}

let overlay = null;

/** Oçiq drawer yoki modalni yopadi. */
export function closeOverlay() {
  if (!overlay) return;
  for (const node of overlay) node.remove();
  overlay = null;
  document.removeEventListener("keydown", onEscape);
}

function onEscape(event) {
  if (event.key === "Escape") closeOverlay();
}

function mount(panel) {
  closeOverlay();
  const scrim = h("div", { class: "scrim", onclick: closeOverlay });
  overlay = [scrim, panel];
  document.body.append(scrim, panel);
  document.addEventListener("keydown", onEscape);
  refreshIcons();
  panel.querySelector("button, input, select, a")?.focus();
}

/** Ong tomondagi 420px drawer. */
export function openDrawer(title, body) {
  const panel = h(
    "aside",
    { class: "drawer", role: "dialog", "aria-modal": "true", "aria-label": title },
    h(
      "div",
      { class: "drawer-head" },
      h("h2", { style: { flex: "1" } }, title),
      h("button", { class: "btn btn-ghost icon-btn", "aria-label": "Yopiş", onclick: closeOverlay }, icon("x")),
    ),
    h("div", { class: "drawer-body" }, body),
  );
  mount(panel);
}

/**
 * Qaytarib bölmaydigan amal uçun modal: nomini yozib tasdiqlaş.
 * @returns {Promise<boolean>}
 */
export function confirmDanger({ title, text, confirmText, actionLabel }) {
  return new Promise((resolve) => {
    const input = h("input", { class: "field", style: { width: "100%" }, "aria-label": "Tasdiqlaş matni" });
    const ok = h("button", { class: "btn btn-danger", disabled: true }, icon("trash-2", 16), actionLabel);
    input.addEventListener("input", () => {
      ok.disabled = input.value.trim() !== confirmText;
    });
    const finish = (result) => {
      closeOverlay();
      resolve(result);
    };
    ok.addEventListener("click", () => finish(true));
    const panel = h(
      "div",
      { class: "modal", role: "alertdialog", "aria-modal": "true", "aria-label": title },
      h("h2", {}, title),
      h("p", { class: "muted", style: { margin: "0" } }, text),
      h("label", { class: "label" }, `Tasdiqlaş uçun "${confirmText}" deb yozing`, input),
      h(
        "div",
        { class: "modal-actions" },
        h("button", { class: "btn", onclick: () => finish(false) }, "Bekor qiliş"),
        ok,
      ),
    );
    mount(panel);
    input.focus();
  });
}

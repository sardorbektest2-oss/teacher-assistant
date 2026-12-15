// "Sozlamalar" bölimi: guruhlar va tizim holati

import { api } from "../api.js";
import { badge, confirmDanger, fill, h, icon, refreshIcons, toast } from "../ui.js";

const SECTIONS = [
  { key: "groups", label: "Guruhlar", iconName: "users" },
  { key: "system", label: "Tizim holati", iconName: "activity" },
];

let current = "groups";

function fieldError(message) {
  return h("div", { class: "error-text", role: "alert" }, icon("circle-alert", 16), message);
}

function createCard(ctx) {
  const input = h("input", {
    class: "field",
    placeholder: "Masalan: PE-1",
    "aria-label": "Yangi guruh nomi",
    maxlength: "64",
  });
  const slot = h("div");
  const submit = async (event) => {
    event.preventDefault();
    try {
      await api("/api/groups", { method: "POST", body: { name: input.value } });
      toast("Guruh yaratildi", input.value.trim());
      await ctx.reloadGroups();
      ctx.rerender();
    } catch (error) {
      fill(slot, fieldError(error.message));
      refreshIcons();
    }
  };
  return h(
    "section",
    { class: "card" },
    h("div", { class: "card-head" }, h("h2", {}, "Yangi guruh")),
    h(
      "form",
      { class: "inline-form", onsubmit: submit },
      input,
      h("button", { class: "btn btn-primary", type: "submit" }, icon("plus", 16), "Yaratiş"),
    ),
    slot,
    h(
      "div",
      { class: "hint" },
      'Yangi öquvçilar avval "Umumiy" guruhga tuşadi. Ularni "Öquvçilar" bölimida guruhga ötkazasiz.',
    ),
  );
}

async function deleteGroup(ctx, group) {
  const ok = await confirmDanger({
    title: "Guruhni öçiriş",
    text: `"${group.name}" öçiriladi. Undagi ${group.students} ta öquvçi "Umumiy" guruhga qaytadi. Sessiya natijalari saqlanadi.`,
    confirmText: group.name,
    actionLabel: "Öçiriş",
  });
  if (!ok) return;
  try {
    await api(`/api/groups/${group.id}`, { method: "DELETE" });
    toast("Guruh öçirildi", group.name);
    await ctx.reloadGroups();
    ctx.rerender();
  } catch (error) {
    toast("Öçirilmadi", error.message, "error");
  }
}

function startRename(ctx, group, slots) {
  const input = h("input", { class: "field", value: group.name, "aria-label": "Guruh nomi", maxlength: "64" });
  const save = async () => {
    try {
      await api(`/api/groups/${group.id}`, { method: "PATCH", body: { name: input.value } });
      toast("Saqlandi", input.value.trim());
      await ctx.reloadGroups();
      ctx.rerender();
    } catch (error) {
      toast("Saqlanmadi", error.message, "error");
    }
  };
  fill(slots.name, input);
  fill(
    slots.actions,
    h("button", { class: "btn btn-primary btn-sm", onclick: save }, "Saqlaş"),
    h("button", { class: "btn btn-sm", onclick: () => ctx.rerender() }, "Bekor qiliş"),
  );
  input.focus();
}

function groupRow(ctx, group) {
  const slots = { name: h("strong", {}, group.name), actions: h("div", { class: "pager" }) };
  slots.actions.append(
    h(
      "button",
      { class: "btn btn-sm", type: "button", onclick: () => startRename(ctx, group, slots) },
      icon("pencil", 16),
      "Nomini özgartiriş",
    ),
  );
  if (!group.is_default) {
    const label = `${group.name} guruhini öçiriş`;
    slots.actions.append(
      h(
        "button",
        { class: "btn btn-sm icon-btn", "aria-label": label, onclick: () => deleteGroup(ctx, group) },
        icon("trash-2", 16),
      ),
    );
  }
  return h(
    "div",
    { class: "row-line" },
    h(
      "div",
      { style: { display: "flex", gap: "10px", alignItems: "center", flex: "1" } },
      slots.name,
      group.is_default ? badge("Asosiy", "var(--link)") : null,
      h("span", { class: "muted" }, `${group.students} öquvçi`),
    ),
    slots.actions,
  );
}

function groupsPanel(ctx) {
  return [
    createCard(ctx),
    h(
      "section",
      { class: "card" },
      h("div", { class: "card-head" }, h("h2", {}, "Guruhlar")),
      ctx.groups.map((g) => groupRow(ctx, g)),
    ),
  ];
}

async function systemPanel() {
  const health = await api("/api/health");
  const tone = (status) =>
    status === "ok" ? "var(--success)" : status === "disabled" ? "var(--text-muted)" : "var(--danger)";
  const label = { ok: "işlayapti", error: "xato", disabled: "öçiq" };
  const line = (title, status, extra) =>
    h(
      "div",
      { class: "row-line" },
      h("div", {}, h("strong", {}, title), extra ? h("div", { class: "hint" }, extra) : null),
      badge(label[status] ?? status, tone(status)),
    );
  return h(
    "section",
    { class: "card" },
    h("div", { class: "card-head" }, h("h2", {}, "Tizim holati")),
    line("Ma'lumotlar bazasi", health.database),
    line("Telegram bot", health.bot, health.bot_error),
    h("div", { class: "row-line" }, h("strong", {}, "Build"), h("code", { class: "muted" }, health.build)),
  );
}

/** "Sozlamalar" bölimini çizadi. */
export async function renderSettings(root, ctx) {
  const panel = h("div", { style: { display: "grid", gap: "16px" } });
  const list = h(
    "nav",
    { class: "card section-list", "aria-label": "Sozlamalar bölimlari" },
    SECTIONS.map((s) =>
      h(
        "button",
        {
          type: "button",
          "aria-current": String(current === s.key),
          onclick: () => {
            current = s.key;
            ctx.rerender();
          },
        },
        icon(s.iconName),
        s.label,
      ),
    ),
  );
  fill(
    root,
    h(
      "div",
      { class: "page-head" },
      h("div", {}, h("h1", {}, "Sozlamalar"), h("p", { class: "muted" }, "Guruhlar va tizim holati")),
    ),
    h("div", { class: "settings" }, list, panel),
  );
  fill(panel, ...(current === "groups" ? groupsPanel(ctx) : [await systemPanel()]));
  refreshIcons();
}

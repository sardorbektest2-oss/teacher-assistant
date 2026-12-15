// "Öquvçilar" bölimi: qidiruv, guruh chip'lari, saralaş, sahifalaş, guruhga ötkaziş, tafsilot drawer'i

import { api, query } from "../api.js";
import { emptyState, fill, fmtDate, fmtScore, h, icon, refreshIcons, skeleton, toast } from "../ui.js";
import { groupSelect, moveStudents, openStudent } from "./student-drawer.js";

const view = { page: 1, size: 20, sort: "name", order: "asc", search: "", selected: new Set() };

const COLUMNS = [
  { key: "name", label: "Ism" },
  { key: null, label: "Guruh" },
  { key: "answers", label: "Javoblar", num: true },
  { key: "avg_score", label: "Örtaça ball", num: true },
  { key: "last_activity", label: "Oxirgi faollik" },
];

function chips(ctx) {
  const total = ctx.groups.reduce((sum, g) => sum + g.students, 0);
  const chip = (label, count, groupId) =>
    h(
      "button",
      {
        class: "chip",
        type: "button",
        "aria-pressed": String(ctx.state.groupId === groupId),
        onclick: () => {
          ctx.state.groupId = groupId;
          view.page = 1;
          ctx.rerender();
        },
      },
      label,
      h("span", { class: "count" }, String(count)),
    );
  return h(
    "div",
    { class: "chips", role: "group", "aria-label": "Guruh filtri" },
    chip("Hammasi", total, null),
    ctx.groups.map((g) => chip(g.name, g.students, g.id)),
  );
}

function header(ctx) {
  return h(
    "tr",
    {},
    h("th", {}, h("span", { class: "sr-only" }, "Tanlaş")),
    COLUMNS.map((col) => {
      if (!col.key) return h("th", {}, col.label);
      const activeSort = view.sort === col.key;
      const arrow = activeSort ? icon(view.order === "asc" ? "arrow-up" : "arrow-down", 16) : null;
      const sortButton = h(
        "button",
        {
          type: "button",
          onclick: () => {
            view.order = activeSort && view.order === "asc" ? "desc" : "asc";
            view.sort = col.key;
            ctx.rerender();
          },
        },
        col.label,
        arrow,
      );
      return h(
        "th",
        {
          class: col.num ? "num" : "",
          "aria-sort": activeSort ? (view.order === "asc" ? "ascending" : "descending") : null,
        },
        sortButton,
      );
    }),
  );
}

function row(ctx, s) {
  const box = h("input", {
    type: "checkbox",
    "aria-label": `${s.full_name} ni tanlaş`,
    checked: view.selected.has(s.id),
  });
  box.addEventListener("click", (event) => event.stopPropagation());
  box.addEventListener("change", () => {
    if (box.checked) view.selected.add(s.id);
    else view.selected.delete(s.id);
    ctx.rerender();
  });
  return h(
    "tr",
    {
      "aria-selected": String(view.selected.has(s.id)),
      tabindex: "0",
      onclick: () => openStudent(ctx, s.id),
      onkeydown: (e) => e.key === "Enter" && openStudent(ctx, s.id),
    },
    h("td", {}, box),
    h("td", {}, s.full_name),
    h("td", {}, s.group_name),
    h("td", { class: "num" }, String(s.answers)),
    h("td", { class: "num score" }, fmtScore(s.avg_score)),
    h("td", { class: "muted" }, fmtDate(s.last_activity)),
  );
}

function bulkBar(ctx) {
  if (!view.selected.size) return null;
  const select = groupSelect(ctx, null);
  const move = h("button", { class: "btn btn-primary btn-sm" }, icon("folder-input", 16), "Guruhga ötkaziş");
  move.addEventListener("click", async () => {
    try {
      await moveStudents(ctx, [...view.selected], Number(select.value));
      view.selected.clear();
      ctx.rerender();
    } catch (error) {
      toast("Ötkazilmadi", error.message, "error");
    }
  });
  const clear = h(
    "button",
    {
      class: "btn btn-ghost btn-sm",
      onclick: () => {
        view.selected.clear();
        ctx.rerender();
      },
    },
    "Bekor qiliş",
  );
  return h("div", { class: "bulk-bar" }, h("strong", {}, `${view.selected.size} ta tanlandi`), select, move, clear);
}

function footer(ctx, data) {
  const first = data.total ? (data.page - 1) * data.size + 1 : 0;
  const last = Math.min(data.page * data.size, data.total);
  const pages = Math.max(1, Math.ceil(data.total / data.size));
  const go = (page) => {
    view.page = page;
    ctx.rerender();
  };
  const size = h(
    "select",
    { class: "field", "aria-label": "Sahifa hajmi" },
    [10, 20, 50].map((n) => h("option", { value: n, selected: n === view.size }, `${n} ta`)),
  );
  size.addEventListener("change", () => {
    view.size = Number(size.value);
    go(1);
  });
  return h(
    "div",
    { class: "table-foot" },
    h("span", { class: "num" }, `${first}–${last} / ${data.total}`),
    h(
      "div",
      { class: "pager" },
      size,
      h(
        "button",
        {
          class: "btn btn-sm icon-btn",
          "aria-label": "Oldingi sahifa",
          disabled: data.page <= 1,
          onclick: () => go(data.page - 1),
        },
        icon("chevron-left", 16),
      ),
      h("span", { class: "num" }, `${data.page} / ${pages}`),
      h(
        "button",
        {
          class: "btn btn-sm icon-btn",
          "aria-label": "Keyingi sahifa",
          disabled: data.page >= pages,
          onclick: () => go(data.page + 1),
        },
        icon("chevron-right", 16),
      ),
    ),
  );
}

function searchField(ctx) {
  const input = h("input", {
    class: "field",
    type: "search",
    placeholder: "Ism böyiça qidiruv",
    value: view.search,
    "aria-label": "Ism böyiça qidiruv",
  });
  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      view.search = input.value;
      view.page = 1;
      ctx.rerender({ keepFocus: "search" });
    }, 300);
  });
  input.dataset.focusKey = "search";
  return h("div", { class: "field-wrap" }, icon("search", 16), input);
}

function emptyStudents() {
  return view.search
    ? emptyState({ iconName: "search-x", title: "Heç kim topilmadi", text: "Boşqa ism bilan qidirib köring." })
    : emptyState({
        iconName: "user-plus",
        tone: "var(--cat-water)",
        title: "Birinçi öquvçini taklif qiling",
        text: "Öquvçilar botga /start yozib, ismini kiritişi kifoya.",
      });
}

function table(ctx, items) {
  const rows = items.map((s) => row(ctx, s));
  return h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, header(ctx)), h("tbody", {}, rows)));
}

function pageHead() {
  const text = "Botda röyxatdan ötganlar va ularning natijalari";
  return h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Öquvçilar"), h("p", { class: "muted" }, text)));
}

/** "Öquvçilar" bölimini çizadi. */
export async function renderStudents(root, ctx) {
  const card = h("section", { class: "card" }, skeleton(40), h("div", { style: { height: "10px" } }), skeleton(240));
  fill(root, pageHead(), card);
  refreshIcons();
  const { search, sort, order, page, size } = view;
  const data = await api(`/api/students${query({ group_id: ctx.state.groupId, search, sort, order, page, size })}`);
  fill(
    card,
    h("div", { class: "toolbar" }, searchField(ctx), chips(ctx)),
    bulkBar(ctx),
    data.items.length ? [table(ctx, data.items), footer(ctx, data)] : emptyStudents(),
  );
  refreshIcons();
  // "Umumiy" bölimidagi reytingdan kelganda öquvçi tafsilotini oçamiz
  if (ctx.state.pendingStudent) {
    const id = ctx.state.pendingStudent;
    ctx.state.pendingStudent = null;
    await openStudent(ctx, id);
  }
}

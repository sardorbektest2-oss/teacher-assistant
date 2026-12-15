// "Sessiyalar" bölimi: jadval va sessiya tafsiloti (#sessions/<id>)

import { api, query } from "../api.js";
import { badge, emptyState, fill, fmtDate, fmtScore, h, icon, refreshIcons, skeleton } from "../ui.js";

const view = { page: 1, size: 20 };

const LEVELS = { easy: "oson", medium: "örta", hard: "qiyin" };
const STATUS = { active: ["Faol", "var(--success)"], closed: ["Yakunlangan", "var(--text-muted)"] };
const PARTICIPANT = {
  done: ["tugatdi", "var(--success)"],
  in_progress: ["tugatmadi", "var(--warning)"],
  unreachable: ["yetib bölmadi", "var(--danger)"],
};

function sessionRow(s) {
  const open = () => {
    window.location.hash = `#sessions/${s.id}`;
  };
  return h(
    "tr",
    { tabindex: "0", onclick: open, onkeydown: (e) => e.key === "Enter" && open() },
    h("td", { class: "muted" }, fmtDate(s.started_at)),
    h("td", {}, s.topic),
    h("td", {}, LEVELS[s.difficulty] ?? s.difficulty),
    h("td", {}, s.audience),
    h("td", { class: "num" }, `${s.finished}/${s.participants}`),
    h("td", { class: "num" }, String(s.answers)),
    h("td", { class: "num score" }, fmtScore(s.avg_score)),
    h("td", {}, badge(...(STATUS[s.status] ?? [s.status]))),
  );
}

function groupFilter(ctx) {
  const select = h(
    "select",
    { class: "field", "aria-label": "Guruh" },
    h("option", { value: "" }, "Barça guruhlar"),
    ctx.groups.map((g) => h("option", { value: g.id, selected: ctx.state.groupId === g.id }, g.name)),
  );
  select.addEventListener("change", () => {
    ctx.state.groupId = select.value ? Number(select.value) : null;
    view.page = 1;
    ctx.rerender();
  });
  return select;
}

function pager(ctx, data) {
  const pages = Math.max(1, Math.ceil(data.total / data.size));
  const first = data.total ? (data.page - 1) * data.size + 1 : 0;
  const go = (page) => {
    view.page = page;
    ctx.rerender();
  };
  return h(
    "div",
    { class: "table-foot" },
    h("span", { class: "num" }, `${first}–${Math.min(data.page * data.size, data.total)} / ${data.total}`),
    h(
      "div",
      { class: "pager" },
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

async function renderList(root, ctx) {
  const card = h("section", { class: "card" }, skeleton(40), h("div", { style: { height: "10px" } }), skeleton(220));
  fill(
    root,
    h(
      "div",
      { class: "page-head" },
      h("div", {}, h("h1", {}, "Sessiyalar"), h("p", { class: "muted" }, "Yuborilgan savollar va natijalar")),
    ),
    card,
  );
  refreshIcons();
  const data = await api(`/api/sessions${query({ group_id: ctx.state.groupId, page: view.page, size: view.size })}`);
  const headers = ["Sana", "Mavzu", "Daraja", "Kimga", "Tugatdi", "Javoblar", "Örtaça ball", "Holat"];
  const table = h(
    "div",
    { class: "table-wrap" },
    h(
      "table",
      {},
      h(
        "thead",
        {},
        h(
          "tr",
          {},
          headers.map((t, i) => h("th", { class: i >= 4 && i <= 6 ? "num" : "" }, t)),
        ),
      ),
      h("tbody", {}, data.items.map(sessionRow)),
    ),
  );
  fill(
    card,
    h("div", { class: "toolbar" }, groupFilter(ctx)),
    data.items.length
      ? [table, pager(ctx, data)]
      : emptyState({
          iconName: "send",
          tone: "var(--cat-energy)",
          title: "Birinçi savollarni yuboring",
          text: 'Botga yozing: "Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering".',
        }),
  );
  refreshIcons();
}

function questionItem(q) {
  const graded = q.score !== null && q.score !== undefined;
  return h(
    "div",
    { class: "qa-item" },
    h(
      "div",
      { class: "qa-head" },
      h("strong", {}, `${q.position}. ${q.subtopic}`),
      graded
        ? h("span", { class: "score" }, `${q.score}/10`)
        : badge(q.answer ? "baholanmadi" : "javob yöq", q.answer ? "var(--danger)" : "var(--text-muted)"),
    ),
    h("p", {}, q.text),
    q.answer ? h("p", { class: "muted" }, icon("corner-down-right", 16), " ", q.answer) : null,
    q.feedback ? h("p", { class: "muted" }, icon("message-circle", 16), " ", q.feedback) : null,
  );
}

function participant(p, index) {
  return h(
    "details",
    { class: "group-item", open: index === 0 },
    h(
      "summary",
      {},
      h("span", { class: "chev" }, icon("chevron-right", 16)),
      h("strong", { style: { flex: "1" } }, p.name),
      badge(...(PARTICIPANT[p.status] ?? [p.status])),
      h("span", { class: "score" }, `${p.score}/${p.max_score}`),
    ),
    h("div", { class: "qa" }, p.questions.map(questionItem)),
  );
}

function prop(label, value) {
  return h("div", {}, h("dt", {}, label), h("dd", {}, value));
}

async function renderDetail(root, id) {
  fill(root, skeleton(32, "40%"), h("div", { style: { height: "16px" } }), skeleton(320));
  const data = await api(`/api/sessions/${id}`);
  const s = data.session;
  fill(
    root,
    h(
      "nav",
      { class: "crumbs", "aria-label": "Yöl" },
      h("a", { href: "#sessions" }, "Sessiyalar"),
      icon("chevron-right", 16),
      h("span", {}, `#${s.id}`),
    ),
    h(
      "div",
      { class: "page-head" },
      h(
        "div",
        { style: { display: "flex", gap: "12px", alignItems: "center" } },
        h("h1", {}, s.topic),
        badge(...(STATUS[s.status] ?? [s.status])),
      ),
    ),
    h(
      "div",
      { class: "detail" },
      h(
        "section",
        { class: "card" },
        h("div", { class: "card-head" }, h("h2", {}, "Öquvçilar natijasi")),
        data.participants.length
          ? data.participants.map(participant)
          : emptyState({ iconName: "users", title: "Qatnaşçilar yöq" }),
      ),
      h(
        "aside",
        { class: "card" },
        h(
          "dl",
          { class: "props" },
          prop("Daraja", LEVELS[s.difficulty] ?? s.difficulty),
          prop("Kimga", s.audience),
          prop("Boşlangan", fmtDate(s.started_at)),
          prop("Tugatdi", `${s.finished}/${s.participants}`),
          prop("Javoblar", String(s.answers)),
          prop("Örtaça ball", fmtScore(s.avg_score)),
          prop("Ustoz buyruği", data.command),
        ),
      ),
    ),
  );
  refreshIcons();
}

/** "Sessiyalar" bölimi: `param` bölsa — tafsilot. */
export async function renderSessions(root, ctx, param) {
  if (param) await renderDetail(root, Number(param));
  else await renderList(root, ctx);
}

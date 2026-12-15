// "Umumiy" bölimi: filtrlar, KPI, trend, mavzular, darajalar, eng yaxşi öquvçilar

import { api, query } from "../api.js";
import { donutChart, lineChart, rankingChart, seriesColor } from "../charts.js";
import { countUp, emptyState, fill, fmtNumber, fmtPercent, fmtScore, h, icon, refreshIcons, skeleton } from "../ui.js";

const RANGES = [
  { days: 7, label: "7 kun" },
  { days: 30, label: "30 kun" },
  { days: null, label: "Hammasi" },
];

const EMPTY = "Hozirça ma'lumot mavjud emas";

function filters(ctx, rerender) {
  const select = h(
    "select",
    { class: "field", "aria-label": "Guruh" },
    h("option", { value: "" }, "Barça guruhlar"),
    ctx.groups.map((g) => h("option", { value: g.id, selected: ctx.state.groupId === g.id }, g.name)),
  );
  select.addEventListener("change", () => {
    ctx.state.groupId = select.value ? Number(select.value) : null;
    rerender();
  });
  const ranges = h(
    "div",
    { class: "segmented", role: "group", "aria-label": "Davr" },
    RANGES.map((range) =>
      h(
        "button",
        {
          type: "button",
          "aria-pressed": String(ctx.state.days === range.days),
          onclick: () => {
            ctx.state.days = range.days;
            rerender();
          },
        },
        range.label,
      ),
    ),
  );
  return h("div", { class: "filters" }, select, ranges);
}

function tile({ iconName, tone, label, hint }, valueNode) {
  return h(
    "section",
    { class: "card lift" },
    h(
      "div",
      { class: "card-head" },
      h("div", { class: "tile-icon", style: { "--tone": tone } }, icon(iconName)),
      h("span", { class: "kpi-label" }, label),
    ),
    valueNode,
    h("div", { class: "kpi-hint" }, hint),
  );
}

function kpiTiles(kpis) {
  const items = [
    {
      key: "students",
      iconName: "users",
      tone: "var(--cat-water)",
      label: "Öquvçilar",
      hint: "röyxatdan ötgan",
      format: fmtNumber,
    },
    {
      key: "sessions",
      iconName: "clipboard-list",
      tone: "var(--cat-energy)",
      label: "Sessiyalar",
      hint: "tanlangan davrda",
      format: fmtNumber,
    },
    {
      key: "avg_score",
      iconName: "star",
      tone: "var(--cat-light)",
      label: "Örtaça ball",
      hint: "10 ballik şkala",
      format: (v) => (v === null ? "—" : `${fmtScore(v)} / 10`),
    },
    {
      key: "answer_rate",
      iconName: "circle-check",
      tone: "var(--cat-plant)",
      label: "Javob foizi",
      hint: "berilgan savollardan",
      format: fmtPercent,
    },
  ];
  return items.map((item) => {
    const value = h("div", { class: "kpi-value" }, "0");
    countUp(value, kpis[item.key], item.format);
    return tile(item, value);
  });
}

function chartCard({ title, iconName, tone, cls, legend, tall, ariaLabel }, hasData, drawChart) {
  const canvas = h("canvas", { role: "img", "aria-label": ariaLabel }, ariaLabel);
  const body = hasData
    ? [legend ?? null, h("div", { class: `chart-box${tall ? " tall" : ""}` }, canvas)]
    : emptyState({ iconName, tone, title: EMPTY, text: "Ustoz savol yuborgandan keyin şu yerda körinadi." });
  const card = h(
    "section",
    { class: `card lift ${cls}` },
    h(
      "div",
      { class: "card-head" },
      h("div", { class: "tile-icon", style: { "--tone": tone } }, icon(iconName)),
      h("h2", {}, title),
    ),
    body,
  );
  if (hasData) requestAnimationFrame(() => drawChart(canvas));
  return card;
}

function lineLegend(label) {
  return h(
    "div",
    { class: "legend" },
    h("span", {}, h("i", { class: "line-sample", style: { "--c": "var(--series-1)" } }), label),
  );
}

function donutLegend(items) {
  const total = items.reduce((sum, item) => sum + item.sessions, 0);
  return h(
    "div",
    { class: "legend" },
    items.map((item, i) =>
      h(
        "span",
        {},
        h("i", { class: "swatch", style: { "--c": seriesColor(i + 1) } }),
        `${item.label} — ${Math.round((item.sessions / total) * 100)}%`,
      ),
    ),
  );
}

function topStudents(students, ctx) {
  const body = students.length
    ? h(
        "div",
        { class: "rank" },
        students.map((s) =>
          h(
            "div",
            { class: "rank-row" },
            h(
              "a",
              {
                href: "#students",
                onclick: () => {
                  ctx.state.pendingStudent = s.id;
                },
              },
              s.name,
            ),
            h("span", { class: "score" }, fmtScore(s.avg_score)),
            h("div", { class: "bar", "aria-hidden": "true" }, h("i", { style: { width: `${s.avg_score * 10}%` } })),
          ),
        ),
      )
    : emptyState({ iconName: "trophy", tone: "var(--cat-light)", title: EMPTY });
  return h(
    "section",
    { class: "card lift" },
    h(
      "div",
      { class: "card-head" },
      h("div", { class: "tile-icon", style: { "--tone": "var(--cat-light)" } }, icon("trophy")),
      h("h2", {}, "Eng yaxşi öquvçilar"),
    ),
    body,
  );
}

function trendCard(trend) {
  const labels = trend.map((p) => new Date(p.date).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit" }));
  const meta = {
    title: "Örtaça ball trendi",
    iconName: "trending-up",
    tone: "var(--link)",
    cls: "span-2 row-2",
    legend: lineLegend("Sessiya örtaça bali"),
    tall: true,
    ariaLabel: "Har sessiyaning örtaça bali, vaqt böyiça",
  };
  const values = trend.map((p) => p.avg_score);
  return chartCard(meta, trend.length > 0, (canvas) => lineChart(canvas, labels, values, "Ball (0–10)"));
}

function topicsCard(byTopic) {
  const topics = [...byTopic].sort((a, b) => (b.avg_score ?? 0) - (a.avg_score ?? 0));
  const meta = {
    title: "Mavzular böyiça örtaça ball",
    iconName: "book-open",
    tone: "var(--cat-energy)",
    cls: "span-2",
    ariaLabel: "Mavzular böyiça örtaça ball, kattasi birinçi",
  };
  const labels = topics.map((t) => t.topic);
  const values = topics.map((t) => t.avg_score);
  return chartCard(meta, topics.length > 0, (canvas) => rankingChart(canvas, labels, values, "Ball (0–10)"));
}

function difficultyCard(items) {
  const meta = {
    title: "Daraja taqsimoti",
    iconName: "chart-pie",
    tone: "var(--cat-water)",
    cls: "",
    legend: donutLegend(items),
    ariaLabel: "Sessiyalarning daraja böyiça ulişi",
  };
  const colors = items.map((_, i) => seriesColor(i + 1));
  const draw = (canvas) =>
    donutChart(
      canvas,
      items.map((d) => d.label),
      items.map((d) => d.sessions),
      colors,
    );
  return chartCard(meta, items.length > 0, draw);
}

function charts(data, ctx) {
  return [
    trendCard(data.trend),
    topicsCard(data.by_topic),
    difficultyCard(data.by_difficulty),
    topStudents(data.top_students, ctx),
  ];
}

/** "Umumiy" bölimini çizadi. */
export async function renderOverview(root, ctx) {
  const rerender = () => ctx.rerender();
  const grid = h(
    "div",
    { class: "bento" },
    [1, 2, 3, 4].map(() =>
      h(
        "section",
        { class: "card" },
        skeleton(36, "36px"),
        h("div", { style: { height: "12px" } }),
        skeleton(28, "60%"),
      ),
    ),
  );
  fill(
    root,
    h(
      "div",
      { class: "page-head" },
      h("div", {}, h("h1", {}, "Umumiy"), h("p", { class: "muted" }, "Öquvçilar natijalari bir qaraşda")),
    ),
    filters(ctx, rerender),
    grid,
  );
  refreshIcons();
  const data = await api(`/api/stats/overview${query({ group_id: ctx.state.groupId, days: ctx.state.days })}`);
  fill(grid, ...kpiTiles(data.kpis), ...charts(data, ctx));
  refreshIcons();
}

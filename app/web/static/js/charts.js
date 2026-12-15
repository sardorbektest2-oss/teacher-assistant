// Chart.js: tema tokenlari CSS'dan öqiladi (canvas CSS özgaruvçilarini tuşunmaydi)

const active = new Set();

function tokens() {
  const css = getComputedStyle(document.documentElement);
  const read = (name) => css.getPropertyValue(name).trim();
  return {
    text: read("--text"),
    muted: read("--text-muted"),
    border: read("--border"),
    grid: read("--grid"),
    surface: read("--surface"),
    tooltip: read("--tooltip-bg"),
    series: [read("--series-1"), read("--series-2"), read("--series-3")],
  };
}

function withAlpha(hex, alpha) {
  const value = Number.parseInt(hex.slice(1), 16);
  return `rgba(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255}, ${alpha})`;
}

function baseOptions(t) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? false : { duration: 400 },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: t.tooltip,
        borderColor: t.border,
        borderWidth: 1,
        titleColor: t.text,
        bodyColor: t.text,
        cornerRadius: 8,
        padding: 10,
      },
    },
  };
}

function axis(t, { grid = true, title = "" } = {}) {
  return {
    border: { color: t.border },
    grid: { display: grid, color: t.grid },
    ticks: { color: t.muted, font: { family: "Inter" } },
    title: { display: Boolean(title), text: title, color: t.muted },
  };
}

function draw(canvas, config) {
  if (!window.Chart) return null;
  const chart = new window.Chart(canvas, config);
  active.add(chart);
  return chart;
}

/** Bölim almaşganda eski grafiklarni tozalaydi. */
export function destroyCharts() {
  for (const chart of active) chart.destroy();
  active.clear();
}

/** Seriya rangi (1 dan boşlanadi). */
export function seriesColor(index) {
  return tokens().series[(index - 1) % 3];
}

/** Vaqt böyiça trend: 2px çiziq, 10% maydon, krosxer tooltip. */
export function lineChart(canvas, labels, values, label) {
  const t = tokens();
  const options = baseOptions(t);
  options.interaction = { mode: "index", intersect: false };
  options.scales = {
    x: axis(t, { grid: false }),
    y: { ...axis(t, { title: label }), suggestedMin: 0, suggestedMax: 10 },
  };
  return draw(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label,
          data: values,
          borderColor: t.series[0],
          backgroundColor: withAlpha(t.series[0], 0.1),
          borderWidth: 2,
          tension: 0.35,
          fill: true,
          pointRadius: 3,
          spanGaps: true,
        },
      ],
    },
    options,
  });
}

/** Reyting: gorizontal ustunlar, kattasi birinçi. */
export function rankingChart(canvas, labels, values, label) {
  const t = tokens();
  const options = baseOptions(t);
  options.indexAxis = "y";
  options.scales = { x: { ...axis(t, { title: label }), suggestedMin: 0, suggestedMax: 10 }, y: axis(t) };
  return draw(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label,
          data: values,
          backgroundColor: t.series[0],
          borderRadius: { topRight: 4, bottomRight: 4 },
          borderSkipped: false,
          maxBarThickness: 18,
        },
      ],
    },
    options,
  });
}

/** Qismning butunga nisbati: donut, 68% kesim, 2px ajratuvçi. */
export function donutChart(canvas, labels, values, colors) {
  const t = tokens();
  const options = baseOptions(t);
  options.cutout = "68%";
  return draw(canvas, {
    type: "doughnut",
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderColor: t.surface, borderWidth: 2 }] },
    options,
  });
}

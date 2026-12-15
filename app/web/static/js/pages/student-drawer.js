// Öquvçi tafsiloti drawer'i va guruhga ötkaziş

import { api } from "../api.js";
import { badge, closeOverlay, emptyState, fmtDate, fmtScore, h, icon, openDrawer, toast } from "../ui.js";

const GRADING = {
  graded: null,
  pending: ["baholanmoqda", "var(--warning)"],
  failed: ["baholanmadi", "var(--danger)"],
};

export function groupSelect(ctx, value) {
  return h(
    "select",
    { class: "field", "aria-label": "Guruh" },
    ctx.groups.map((g) => h("option", { value: g.id, selected: g.id === value }, g.name)),
  );
}

export async function moveStudents(ctx, ids, groupId) {
  for (const id of ids) await api(`/api/students/${id}`, { method: "PATCH", body: { group_id: groupId } });
  await ctx.reloadGroups();
  toast("Ötkazildi", `${ids.length} ta öquvçi guruhga ötkazildi.`);
}

function answerCard(item) {
  const status = GRADING[item.grading_status];
  return h(
    "div",
    { class: "qa-item" },
    h(
      "div",
      { class: "qa-head" },
      h("strong", {}, item.topic),
      status ? badge(...status) : h("span", { class: "score" }, `${item.score}/10`),
    ),
    h("p", { class: "muted" }, item.question),
    h("p", {}, item.answer),
    item.feedback ? h("p", { class: "muted" }, icon("message-circle", 16), " ", item.feedback) : null,
    h("div", { class: "hint" }, fmtDate(item.answered_at)),
  );
}

export async function openStudent(ctx, id) {
  const data = await api(`/api/students/${id}`);
  const s = data.student;
  const select = groupSelect(ctx, s.group_id);
  const save = h("button", { class: "btn btn-primary btn-sm" }, "Saqlaş");
  save.addEventListener("click", async () => {
    try {
      await moveStudents(ctx, [s.id], Number(select.value));
      closeOverlay();
      ctx.rerender();
    } catch (error) {
      toast("Saqlanmadi", error.message, "error");
    }
  });
  openDrawer(s.full_name, [
    h(
      "dl",
      { class: "props" },
      h("div", {}, h("dt", {}, "Javoblar"), h("dd", {}, String(s.answers))),
      h("div", {}, h("dt", {}, "Örtaça ball"), h("dd", {}, fmtScore(s.avg_score))),
      h("div", {}, h("dt", {}, "Qöşilgan"), h("dd", {}, fmtDate(s.joined_at))),
    ),
    h("label", { class: "label" }, "Guruh"),
    h("div", { class: "inline-form" }, select, save),
    h("h3", { style: { marginTop: "8px" } }, "Javoblar"),
    data.answers.length
      ? data.answers.map(answerCard)
      : emptyState({
          iconName: "message-square",
          title: "Hali javob yöq",
          text: "Ustoz savol yuborgandan keyin şu yerda körinadi.",
        }),
  ]);
}

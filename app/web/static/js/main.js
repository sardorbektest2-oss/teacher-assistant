// Walking skeleton: health holatini körsatadi
const root = document.getElementById("app");

fetch("/api/health")
  .then((response) => response.json())
  .then((health) => {
    root.textContent = `Holat: ${health.status} · DB: ${health.database} · Bot: ${health.bot}`;
  })
  .catch(() => {
    root.textContent = "Server bilan aloqa yöq.";
  });

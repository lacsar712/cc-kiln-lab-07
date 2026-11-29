// 贯验辅助
export function checkPayload(form) {
  return {
    编号: form.编号,
    入窑编号: form.入窑编号,
    硬度: Number(form.硬度),
    色差: Number(form.色差),
  };
}
export async function render_checks(root, api) {
  const [rows, 册, 候选] = await Promise.all([
    api("/api/贯验"), api("/api/禁验"), api("/api/贯验/候选"),
  ]);
  root.innerHTML = "";
  const 灯 = document.createElement("p");
  灯.className = "hint";
  灯.textContent = `禁验灯 ${册.灯} · 验影灯 ${册.验影灯} · 正式贯验 ${册.计数.正式贯验} · 禁验 ${册.计数.禁验} · 禁验影 ${册.计数.禁验影}`;
  const 册表 = document.createElement("table");
  册表.className = "table";
  册表.innerHTML = "<tr><th>入窑</th><th>匣柱编号</th><th>匣盖态</th><th>禁因</th><th>说明</th></tr>" +
    册.禁验.map((r) => `<tr><td>${r.入窑编号}</td><td>${r.匣柱编号}</td><td>${r.匣盖态}</td><td>${r.禁因}</td><td>${r.说明}</td></tr>`).join("");
  const pre = document.createElement("pre");
  pre.className = "card";
  pre.textContent = JSON.stringify({ 正式簿: rows, 禁验册: 册, 未旁路候选: 候选 }, null, 2);
  root.append(灯, 册表, pre);
}
export function meta_checks() {
  return { key: "checks", title: "贯验", product: "窑火台" };
}

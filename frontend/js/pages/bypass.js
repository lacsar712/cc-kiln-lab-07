// 旁路匣辅助
export function bypassReasonOk(reason) {
  return Boolean(String(reason || "").trim());
}
export async function render_bypass(root, api) {
  const [rows, 册] = await Promise.all([api("/api/旁路"), api("/api/禁验")]);
  root.innerHTML = "";
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML = "<tr><th>编号</th><th>匣柱编号</th><th>匣盖态</th><th>入窑</th><th>原因</th><th>禁验指纹</th><th>状态</th></tr>" +
    rows.map((r) => `<tr><td>${r.编号}</td><td>${r.匣柱编号}</td><td>${r.匣盖态}</td><td>${r.入窑编号}</td><td>${r.原因}</td><td>${r.禁验指纹}</td><td>${r.状态}</td></tr>`).join("");
  const 灯 = document.createElement("p");
  灯.className = "hint";
  灯.textContent = `匣册与禁验册同键可对 · 禁验灯 ${册.灯} · 禁验影 ${册.计数.禁验影}`;
  root.append(灯, table);
}
export function meta_bypass() {
  return { key: "bypass", title: "旁路", product: "窑火台" };
}

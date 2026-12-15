"use strict";
const $ = selector => document.querySelector(selector);
const app = $("#app");
const dialog = $("dialog");
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);
const dateTime = ts => ts ? new Date(ts * 1000).toLocaleString("zh-CN", {hour12:false}) : "—";
const phases = {pre:"前测", immediate:"即时测验", delayed_7d:"第 7 天复测"};
const labels = ["初步判断", "取证", "核验", "最终判断"];
const button = (id, text, style = "") =>
  `<button type="button" data-action="${id}" class="${style}">${text}</button>`;
const check = (name, text, required = true) =>
  `<label class="check"><input type="checkbox" name="${name}" ${required ? "required" : ""}>${text}</label>`;
const table = (columns, rows) => `<div class="scroll" tabindex="0"><table>
  <thead><tr>${columns.map(x => `<th>${esc(x)}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(row => `<tr>${row.map(x => `<td>${esc(x)}</td>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`;
function material({stimulus:s, learner_prompt, fixed_ai_advice_pool}) {
  return `<h2>${esc(s.title)}</h2><blockquote>${esc(s.claim)}</blockquote>
    ${s.paragraphs.map(p=>`<p><b>${esc(p.id)}</b>　${esc(p.text)}</p>`).join("")}
    ${s.tables.map(t=>`<h3>${esc(t.id)} · ${esc(t.title)}</h3>`+
      table(["行号",...t.columns], t.rows.map(r=>[r.row_id,...t.columns.map(c=>r.cells[c])]))).join("")}
    <p class="pre">${esc(learner_prompt)}</p><hr>
    <h3>AI 固定建议</h3>${fixed_ai_advice_pool.map(a=>
      `<p><b>${esc(a.display_label)}</b>　${esc(a.text)}</p>`).join("")}`;
}
function showMode(info) {
  const title = {synthetic:"合成演练 · 仅限虚构数据",walkthrough:"成人走查",pilot:"正式试点"}[info.mode];
  $("#mode").textContent = title + " · " + (info.cleanup_only ? "已暂停" : info.provider === "live" ? "在线模型" : "离线回放");
}
function error(text) {
  $("#error").textContent = text;
  $("#error").hidden = !text;
}
async function api(path, body, token, download) {
  const headers = {"Content-Type":"application/json"};
  if (token) headers.Authorization = "Bearer " + token;
  let response;
  try {
    response = await fetch(path, {method:"POST", headers, body:JSON.stringify(body), cache:"no-store", credentials:"omit"});
  } catch {
    throw new Error("未能确认请求结果。请检查网络，重试相同操作或重新登录核对进度。");
  }
  if (!response.ok) {
    const payload = await response.json().catch(()=>({}));
    throw new Error(payload.error || "请求失败，请重新连接。");
  }
  if (!download) return response.json();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await response.blob());
  a.download = download;
  a.click();
  setTimeout(()=> URL.revokeObjectURL(a.href), 30000);
}
let busy = null;
async function execute(fn, action) {
  if (busy) {
    if (busy.action !== "help") return;
    // Opening or cancelling the confirmation leaves the current help request intact.
    if (["exit","askDelete"].includes(action)) return fn();
    if (!["withdraw","delete"].includes(action)) return;
  }
  const task = busy = {action};
  error("");
  document.body.setAttribute("aria-busy","true");
  try {
    await fn();
  } catch (e) {
    if (busy !== task) return;
    if (dialog.open && action !== "help") dialog.close();
    error(e.message);
  } finally {
    if (busy === task) {
      busy = null;
      document.body.removeAttribute("aria-busy");
    }
  }
}
function bind(handler) {
  document.addEventListener("submit", e=>{
    e.preventDefault();
    const f = e.target;
    execute(()=>handler(f.id, Object.fromEntries(new FormData(f)), f), f.id);
  });
  document.addEventListener("click", e=>{
    const target = e.target.closest("[data-action]");
    if (!target) return;
    if (target.dataset.action === "cancel") return dialog.close();
    execute(()=>handler(target.dataset.action, {}, target), target.dataset.action);
  });
}
function modal(title, html) {
  dialog.innerHTML = `<h2 id="dialogTitle">${title}</h2>${html}`;
  dialog.showModal();
}
function loginForm(admin=false) {
  return `<form id="login" autocomplete="off"><label>${admin ? "研究者密钥" : "研究码 / 回访码"}
    <input name="token" type="password" required autocomplete="off" maxlength="256" spellcheck="false"></label>
    <button class="primary">${admin ? "登录工作台" : "进入或继续"}</button></form>`;
}
window.addEventListener("pageshow", event=>{if(event.persisted) location.reload()});

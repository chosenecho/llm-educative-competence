"use strict";
let secret = "", people = [], synthetic = false, live = false;
const stages = {welcome:"未入组",risk:"待风险确认",assessment:"作答中",feedback:"阅读澄清",grading:"待前测评分",
  learning:"协作学习",waiting:"等待回访",followup:"回访登记",late:"已超窗",done:"已结束",withdrawn:"已退出"};
const statuses = {scheduled:"已约定",missed:"未到访",unreachable:"无法联系",declined:"拒绝回访",technical:"技术故障"};
const windows = {early:"未到期",due:"窗口内",late:"已超窗"};
const admin = (action, data={}, file)=>api("/api/admin",{action,...data},secret,file);
const canContact = p => p.followup_eligible && p.contact && ["early","due"].includes(p.followup);
function canRegister(p, status) {
  if (status === "missed") return p.stage === "late";
  if (["scheduled","unreachable"].includes(status)) return canContact(p);
  return true;
}
function list(entries, isFollowup) {
  return entries.map(p=>`<article class="row spread">
    <div><b>${esc(p.pid)}</b><p>${stages[p.stage]}　${phases[p.phase] || ""}</p></div>
    ${isFollowup ? `<div><b>${p.stage==="late" ? "超窗 · 仅登记，不联系" : canContact(p) ? windows[p.followup] : "仅登记，不联系"} · ${statuses[p.status] || "未登记"}</b>
    <p>${dateTime(p.opens)} 至 ${dateTime(p.closes)}</p><p>预约　${dateTime(p.booked)}</p></div>
    <form id="follow-${esc(p.pid)}" class="row"><select required name="status" aria-label="随访状态">
      <option value="">请选择</option>${Object.entries(statuses).filter(([v])=>canRegister(p,v)).map(([v,label])=>
        `<option value="${v}">${label}</option>`).join("")}</select><button>登记</button></form>`:
    p.stage==="grading" ? button("review-"+p.pid,"前测评分","primary") :
    `<span class="muted">${canContact(p)?"同意随访联系":"不联系"}</span>`}
    ${synthetic && p.stage==="waiting" && !isFollowup ? button("advance-"+p.pid,"演练推进至第 7 天") : ""}
    </article>`).join("") || '<p class="muted">暂无记录</p>';
}
function clearView() {
  people = [];
  currentCase = null;
  app.innerHTML = `<p>正在刷新…</p>${button("refresh","返回名单")}`;
}
async function dashboard() {
  if ($("#controls").childElementCount) clearView();
  people = (await admin("queue")).people;
  const follow = people.filter(p=>p.followup_eligible);
  $("#controls").innerHTML=button("logout","退出登录");
  app.innerHTML=`<div class="row spread"><h1>研究进度</h1>
    <div class="row">${button("refresh","刷新名单")}${button("analysis","评分与分析")}${button("invite","＋ 生成研究码","primary")}</div></div>
    ${live ? '<div id="budget"></div>' : ''}
    <section><h2>参与记录 · ${people.length}</h2>
    <p class="muted">待前测评分 ${people.filter(p=>p.stage==="grading").length} 人。身份和联系映射请在研究库外单独保管。</p>
    ${list(people,false)}</section>
    <section><h2>随访名单 · ${follow.length}</h2><p class="muted">仅列可登记随访状态的记录。时间按本机时区显示。联系前请刷新核对授权和预约，标有「不联系」的记录仅可登记。登记不会发送通知。</p>
    ${list(follow,true)}</section>
    <section><h2>研究导出与双人盲评</h2>
    <p>研究数据仅供授权人员在受控目录保存。盲评包含原始作答，请先人工检查自由文本是否暴露身份或组别。分别发放 R1.zip 和 R2.zip，禁止共享总包。</p>
    <div class="row">${button("export","导出去标识记录")}${button("blind","下载双人盲评包")}</div></section>`;
  if (live) {
    try { $("#budget").innerHTML = budgetPanel(await admin("budget")); }
    catch { $("#budget").textContent = "额度状态不可用，请暂停在线求助并核对服务。"; }
  }
}
function review(pid) {
  const p = people.find(p=>p.pid===pid);
  app.innerHTML=`<div class="row spread"><h1>前测评分</h1>${button("refresh","返回名单")}</div>
    <div class="grid"><section>${material(p.pre.view)}</section>
    <section><h2>${esc(pid)}</h2>${labels.map((label,i)=>`<h3>${label}</h3>
    <p class="pre">${esc(p.pre.turns[i] || "未填写")}</p>`).join("")}
    <p>采纳的建议　${esc(p.pre.choice || "未选择")}</p><hr>
    <form id="grade-${esc(pid)}"><label>前测总分（0–8 分）<input type="number" min="0" max="8" step="1" name="score" required></label>
    <p class="muted">依量表逐项评分后填入总分。提交后系统按 0–4 或 5–8 分分层，随机分配协作方式并开放学习。此分数仅用于分层。</p>
    <button class="primary">确认评分并开放学习</button></form></section></div>`;
  app.focus();
}
async function handleAdmin(action,d) {
  if (action==="logout") return location.reload();
  if (action==="analysis") return analysis();
  if (action==="report") return admin("report",{},"analysis.json");
  if (action==="import_ratings") return importRatings(d);
  if (action==="pending_cases") return pendingCases();
  if (action==="adjudicate") return adjudicate(d);
  if (action==="login") {
    secret=d.token.trim();
    try {await dashboard();} catch(e) {secret="";throw e;}
    return;
  }
  if (action==="invite") {
    const invitation = await admin("invite");
    modal("研究码仅显示一次",`<p>参与代号　${esc(invitation.pid)}</p>
      <p>请将下方研究码单独交给对应参与者。首次进入和回访使用同一码。</p>
      <code>${esc(invitation.code)}</code>${button("cancel","已妥善保存","primary")}`);
    dialog.addEventListener("close",()=>{dialog.replaceChildren();execute(dashboard);},{once:true});
    return;
  }
  if (action==="export") return admin("export",{},"events.json");
  if (action==="blind") return admin("blind",{},"ratings-kit.zip");
  if (action.startsWith("review-")) return review(action.slice(7));
  if (action.startsWith("advance-")) await admin("advance",{pid:action.slice(8)});
  if (action.startsWith("grade-")) await admin("grade",{pid:action.slice(6),score:Number(d.score)});
  if (action.startsWith("follow-")) await admin("followup",{pid:action.slice(7),status:d.status});
  await dashboard();
}
bind(handleAdmin);
execute(async()=>{
  const info = await api("/api/study",{action:"info"});
  synthetic = info.mode === "synthetic";
  live = info.provider === "live";
  showMode(info);
  if (info.cleanup_only) {
    app.innerHTML='<section class="narrow"><h1>研究已暂停</h1><p>管理入口已关闭。参与者可以从研究首页撤销联系、退出或删除记录。</p></section>';
    return;
  }
  app.innerHTML=`<section class="narrow"><small>仅限授权研究人员</small><h1>登录研究工作台</h1>
    <p>请在受控设备上操作，完成后退出登录。勿与参与者共用管理页面。</p>${loginForm(true)}</section>`;
});


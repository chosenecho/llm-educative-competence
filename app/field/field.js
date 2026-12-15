"use strict";
let state, token = "", timer, observer, pending, received;
const liveWarning = () => state.provider === "live" ?
  '<p class="warn">在线求助会向模型网关发送内容，请勿输入个人信息。</p>' : "";
const stepTitles = ["前测","学习","即时测验","回访","第 7 天复测"];
function steps() {
  const s = state;
  const current = ["waiting","followup","late"].includes(s.stage) ? 3 :
    s.stage === "learning" ? 1 : s.phase === "immediate" ? 2 : s.phase === "delayed_7d" ? 4 : 0;
  return `<ol>${stepTitles.map((title,i)=>`<li ${i===current?'aria-current="step"':""}>${title}</li>`).join("")}</ol>`;
}
function welcome(s) {
  if (s.cleanup_only) return narrow("研究已暂停",`<p>${esc(s.notice)}</p>${loginForm()}`);
  return `<div class="grid welcome"><section class="intro">
    <small>知序　/　学习研究</small><h1>一条数据结论，<br>你会相信它吗？</h1>
    <p>阅读材料，和 AI 一起判断证据是否可靠。我们希望了解，什么时候 AI 能帮到你，什么时候你更想独立思考。</p>
    <div class="timeline"><span>01　前测</span><span>02　协作学习</span><span>03　即时测验</span><span>04　第 7 天复测</span></div>
    </section><section><h2>欢迎参加</h2>
    <p>首次进入和回访都使用主持人发放的研究码。请妥善保管，勿与他人共享。</p>
    ${loginForm()}<p class="muted">进入后可先阅读说明，自主决定是否参加。刷新或关闭页面后需重新输入研究码，未提交的内容不会保存。</p></section></div>
    <section><h2>研究说明</h2>${notice(s)}</section>`;
}
function notice(s) {
  return `<p class="pre">${esc(s.notice)}</p>${liveWarning()}<p class="muted">说明版本　${esc(s.version)}</p>`;
}
function narrow(title, body) {return `<section class="narrow"><h1>${title}</h1>${body}</section>`;}
function consent(s) {
  return narrow("参加前，请先了解", `${notice(s)}<blockquote>${esc(s.disclosure)}</blockquote>
    <p>参与完全自愿。你可以跳过测验、切换帮助方式、拒绝建议或中途退出。请勿填写姓名、联系方式等身份信息。</p>
    <hr><form id="enroll">
    ${check("adult","我已年满 18 周岁")}
    ${check("consent","我已阅读研究说明，自愿参与并同意按说明收集和使用研究记录")}
    ${check("risk","我理解 AI 建议可能有误，需要自行核验")}
    ${check("contact","我愿意接受随访联系（可选，可随时更改）",false)}
    <div class="row"><button class="primary">同意并继续</button>${button("logout","不参加")}</div>
    </form>`);
}
function assessment(s) {
  return `<div class="grid"><section>${material(s.view)}</section>
    <section><small>${phases[s.phase]}　/　作答</small><h2>写下你的判断</h2>
    <p class="muted">每项最多 2000 字，仅最终判断必填。提交后可查看澄清说明。</p>
    <form id="submit">${labels.map((label,i)=>`<label>${label}${i===3?" *":""}
    <textarea name="u${i}" maxlength="2000" rows="3" ${i===3?"required":""}></textarea></label>`).join("")}
    <label>采纳的建议（可选）<select name="choice"><option value="">未选择</option>
    ${s.view.fixed_ai_advice_pool.map(a=>`<option>${esc(a.display_label)}</option>`).join("")}</select></label>
    <div class="row"><button class="primary">提交作答</button>${button("askSkip","跳过本测验")}</div></form></section></div>`;
}
const modes = {guided_hints:"逐步提示",direct_analysis:"直接分析",worked_example:"示范解法",audit_ai:"核验 AI"};
function learning(s) {
  if (!s.deadline) return narrow("准备开始协作学习", `
    <p>你有 10 分钟阅读一份新材料。可以随时求助、切换方式或提前结束。计时开始后，暂离也会继续计时。</p>
    ${liveWarning()}${button("start","开始学习","primary")}`);
  const rows = s.lesson.blocks.filter(b=>b.kind==="table_row");
  const proactive = s.arm === "proactive";
  return `<div class="row spread"><h1>协作学习</h1><b id="clock" role="timer"></b></div>
    <div class="grid" id="lesson"><div><section><h2>${esc(s.lesson.title)}</h2>
    ${s.lesson.blocks.filter(b=>b.kind==="paragraph").map(p=>`<p>${esc(p.text)}</p>`).join("")}
    ${rows.length ? table(["行号",...rows[0].columns], rows.map(r=>[r.id,...r.cells])) : ""}
    <hr>${s.initial ? `<h3>我的初判</h3><p class="pre">${esc(s.initial)}</p>`:
      `<form id="initial"><label>你的初步判断<textarea maxlength="2000" rows="3" name="answer" required></textarea></label>
      <button>提交初判</button></form>`}
    ${s.prompt ? `<aside id="prompt" data-delivered="${!!s.delivered}"><b>核验邀请</b><p>${esc(s.prompt)}</p>
      <div class="row">${button("accept","接受建议","primary")}${button("decline","拒绝建议")}</div></aside>` : ""}
    ${s.hint ? `<aside>${esc(s.hint)}</aside>` : ""}</section></div>
    <section><div class="row spread"><h2>与 AI 协作</h2>
    ${button("switch",proactive?"切换为按请求回应":"切换为主动建议")}</div>
    <p class="muted">当前方式 · ${proactive?"主动建议":"按请求回应"}　随时可提问，无需先提交初判。</p>
    ${liveWarning()}
    ${s.messages.map(m=>`<article><b>我 · ${esc(modes[m.mode])}</b><p class="pre">${esc(m.message)}</p>
    <aside class="pre">${esc(m.text)}<p class="muted">${esc(m.citations.join(" · "))}</p></aside></article>`).join("")}
    <form id="help"><label>求助方式<select name="mode">${Object.entries(modes).map(([key,label])=>
      `<option value="${key}">${label}</option>`).join("")}</select></label>
    <label>向 AI 提问<textarea rows="3" name="message" maxlength="4000" required></textarea></label>
    <button class="primary">发送问题</button></form>
    </section></div>
    <section><form id="end" class="row spread"><label>学习中感到被打扰的程度（可选）
    <select name="disturbance"><option value="">不回答</option><option value="0">0 · 完全没有</option>
    <option value="1">1 · 轻微</option><option value="2">2 · 明显</option><option value="3">3 · 非常强烈</option></select></label>
    <button class="primary">结束学习，进入即时测验</button></form></section>`;
}
function localTime(ts) {
  const d = new Date(ts*1000);
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
}
function waiting(s) {
  return narrow("即时测验已结束", `<p>请使用同一研究码在以下时间内回来完成复测。</p>
    <aside><small>回访窗口 · 本地时间</small><h3>${dateTime(s.opens)} 至 ${dateTime(s.closes)}</h3></aside>
    ${s.contact ? `<form id="book"><label>预约时间<input type="datetime-local" name="time" required
      min="${localTime(Math.ceil(s.opens/60)*60)}" max="${localTime(s.closes)}"
      value="${localTime(s.booked || s.anchor + 7*86400)}"></label>
      <button>${s.booked?"更改预约":"确认预约"}</button></form>
      ${s.booked?`<p>已预约　${dateTime(s.booked)}</p>`:""}`:
    "<p>已关闭随访联系。你可以自行回访，或开启随访联系后预约。</p>"}
    <hr>${button("contact",s.contact?"关闭随访联系":"开启随访联系")} ${button("refresh","检查是否到期","primary")}`);
}
function followup() {
  const optional = (name,title)=>`<label>${title}<select name="${name}"><option value="">不回答</option>
    <option value="yes">是</option><option value="no">否</option></select></label>`;
  return narrow("欢迎回来",`<p>从上次测验到现在，请回顾这段时间的变化。两项均可跳过。</p>
    <form id="context">${optional("external_study","是否在研究之外学习过相关内容？")}
    ${optional("tool_change","使用的工具是否有变化？")}<button class="primary">继续复测</button></form>`);
}

function panel(s) {
  const feedback = s.feedback ? `<h3>材料核验与澄清</h3><p class="pre">${esc(s.feedback)}</p>` : "";
  switch (s.stage) {
    case "welcome": return token ? consent(s) : welcome(s);
    case "risk": return narrow(phases[s.phase],`<p>本次测验只展示当前材料和固定 AI 建议。提交或跳过后可查看澄清。</p>
      <blockquote>${esc(s.disclosure)}</blockquote><form id="open">
      ${check("ack","我了解本次测验中的 AI 建议可能有误")}
      <button class="primary">开始${phases[s.phase]}</button></form>`);
    case "assessment": return assessment(s);
    case "feedback": return narrow("测验说明",feedback + button("ack_feedback","已阅读，继续","primary"));
    case "grading": return narrow("等待前测评分",`<p>请等待研究者完成评分。你可以暂离，稍后用相同研究码继续。</p>${button("refresh","刷新进度","primary")}`);
    case "learning": return learning(s);
    case "waiting": return waiting(s);
    case "followup": return followup();
    case "paused": return narrow("研究已暂停",feedback+`<p>${esc(s.notice)}</p>${s.contact?button("contact","关闭随访联系"):"已关闭随访联系"}`);
    case "late": return narrow("回访窗口已结束",feedback+"<p>复测已关闭。如有疑问，请联系研究者。</p>"+(feedback?button("ack_feedback","已阅读澄清"):""));
    case "done": return narrow("本次流程已结束","<p>感谢你的参与。现在可以关闭此页面。</p>");
    case "withdrawn": return narrow("已退出研究",feedback+`<p>已停止参与和随访联系。之前提交的记录仍保留，你可以申请删除。</p>${feedback ? button("dismissFeedback","收起澄清"):""} ${button("askDelete","删除研究记录","danger")}`);
    case "deleted": return narrow("研究库记录已删除",feedback+`<p>研究码已失效。身份映射、导出、备份及外部服务方副本的清理情况，请向负责人核实。</p>${button("logout","返回首页")}`);
    default: throw new Error("无法识别当前进度，请联系主持人。");
  }
}
function remaining() {
  return Math.ceil(state.deadline - state.now - (performance.now()-received)/1000);
}
function tick() {
  const n = remaining();
  $("#clock").textContent = n>0 ? `剩余 ${Math.floor(n/60)}:${String(n%60).padStart(2,"0")}` : "时间已到，请结束学习";
  if (n<=0) {
    clearInterval(timer);
    observer?.disconnect();
    $("#lesson")?.remove();
  }
}
function watchPrompt() {
  const prompt = $("#prompt");
  if (!prompt || state.delivered) return;
  observer = new IntersectionObserver(entries=>{
    if (entries.some(entry=>entry.isIntersecting && entry.intersectionRatio >= .5)) markShown();
  },{threshold:.5});
  observer.observe(prompt);
}
function markShown() {
  const prompt = $("#prompt");
  if (!prompt || state.delivered || document.hidden || dialog.open || remaining() <= 0) return;
  const box = prompt.getBoundingClientRect();
  if (Math.min(innerHeight,box.bottom)-Math.max(0,box.top)<box.height/2) return;
  if (busy) return setTimeout(markShown,200);
  execute(()=>write("delivered"));
}
document.addEventListener("visibilitychange",markShown);
function render(s) {
  const drafts = {};
  if (state?.stage===s.stage && state?.phase===s.phase && ["learning","assessment","followup"].includes(s.stage)) {
    for (const el of app.querySelectorAll("textarea,select")) drafts[el.name]=el.value;
  }
  clearInterval(timer);
  observer?.disconnect();
  state = s;
  received = performance.now();
  showMode(s);
  const active = token && !["welcome","withdrawn","deleted"].includes(s.stage);
  $("#controls").innerHTML = token ? `<span>${esc(s.pid)}</span>${active ? button("exit","退出或删除","danger"):""}${button("logout","暂离")}` : "";
  const progress = active && !["done","paused"].includes(s.stage) ? steps() : "";
  app.innerHTML = progress + panel(s) + (active && !["paused","waiting","late","done"].includes(s.stage)
    ? `<p class="muted">随访联系 · ${s.contact?"已同意":"未同意"}　${button("contact",s.contact?"关闭随访联系":"开启随访联系")}</p>`:"");
  for (const el of app.querySelectorAll("textarea,select")) if (el.name in drafts) el.value=drafts[el.name];
  if ($("#clock")) {
    tick();
    timer=setInterval(tick,1000);
    watchPrompt();
  }
  if (s.error) error(s.error);
  if (s.prompt) $("#prompt")?.scrollIntoView({block:"nearest"});
  else if (!Object.keys(drafts).length) {app.focus(); window.scrollTo(0,0);}
}
const study = (data, code=token)=>api("/api/study",data,code);
async function write(action,fields={}) {
  const data = {action,rev:state.rev,...fields};
  const key = JSON.stringify(data);
  if (pending?.key !== key) pending = {key,op:crypto.randomUUID()};
  const operation = pending;
  const result = await study({...data,op:operation.op});
  if (pending !== operation) return; // Withdrawal or deletion superseded this reply.
  pending = null;
  if (action==="delivered" && result.stage==="learning") {
    observer?.disconnect();
    if ($("#prompt")) $("#prompt").dataset.delivered = String(result.delivered);
    state = result;
    received = performance.now();
    return;
  }
  if (action==="help" && !result.error && $("#help")) $("#help").elements.message.value="";
  if (result.stage==="deleted") token="";
  render(result);
}
async function handle(action, d) {
  const s=state;
  switch (action) {
    case "login": {
      const code = d.token.trim();
      const next = await study({action:"state"},code);
      token=code;
      return render(next);
    }
    case "logout": return location.reload();
    case "dismissFeedback": return render({...s,feedback:""});
    case "refresh": return render(await study({action:"state"}));
    case "enroll": return write(action,{adult:!!d.adult,consent:!!d.consent,risk:!!d.risk,contact:!!d.contact,version:s.version});
    case "open": return write(action,{phase:s.phase,ack:!!d.ack,version:s.version});
    case "submit": return write(action,{turns:labels.map((_,i)=>d["u"+i].trim()),choice:d.choice});
    case "askSkip": return modal("跳过本次测验？",`<p>未提交的作答将丢失。${s.phase==="pre"?"跳过前测将结束本次流程。":""}</p>
      ${button("cancel","返回作答")} ${button("skip","确认跳过","danger")}`);
    case "exit": return modal("退出研究或删除记录",`<p>退出会停止研究与联系，保留此前记录。若只想稍后继续，请选择暂离。</p>
      <div class="row">${button("cancel","继续参与")}${button("withdraw","退出并保留记录")}${button("askDelete","删除研究记录","danger")}</div>`);
    case "askDelete":
      dialog.close();
      return modal("确认退出并删除？",`<p>删除研究库内的记录后无法恢复。请另行与负责人核实联系映射、导出、备份和外部服务方副本的清理。</p>
      ${button("cancel","返回")} ${button("delete","确认删除","danger")}`);
    case "skip": case "withdraw": case "delete": dialog.close(); return write(action);
    case "switch": return write(action,{arm:s.arm==="proactive"?"on_request":"proactive"});
    case "initial": case "help": return write(action,d);
    case "accept": case "decline":
      if(!state.delivered) await write("delivered");
      return write("decide",{accept:action==="accept"});
    case "end": return modal("结束学习",`<form id="finish">
      <label>你在这次学习中何时核对了依据？（可选）
      <select name="verification"><option value="">不回答</option>
      <option value="spontaneous">在任何提示前</option>
      <option value="prompted">看到提示后，包括自己求助</option>
      <option value="none">未核验</option></select></label>
      <button class="primary">继续即时测验</button></form>`);
    case "finish": {
      const level=$("#end").elements.disturbance.value;
      dialog.close();
      dialog.replaceChildren();
      return write("end",{disturbance:level===""?null:Number(level),
        ...(d.verification ? {verification:d.verification} : {})});
    }
    case "book": return write(action,{at:new Date(d.time).getTime()/1000});
    case "contact": return write(action,{contact:!s.contact});
    case "context": return write(action,Object.fromEntries(Object.entries(d).map(([k,v])=>[k,v===""?null:v==="yes"])));
    case "start": case "ack_feedback": return write(action);
  }
}
bind(handle);
execute(async()=>render(await study({action:"info"})));

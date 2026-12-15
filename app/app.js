"use strict";
const $ = (q) => document.querySelector(q),
  main = $("#app"),
  modal = $("#modal");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const modes = {
  guided_hints: "逐步提示",
  direct_analysis: "直接分析",
  worked_example: "完整示范",
  audit_ai: "审核 AI",
};
const authors = { ai: "AI 导师", learner: "我", co_constructed: "人机协作", unknown: "归属未定" };
const newId = () => crypto.randomUUID().replaceAll("-", "");
const date = (s) =>
  new Date(s).toLocaleString("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
const paths = {
  book: "M3 5q5-2 9 1 4-3 9-1v15q-5-2-9 0-4-2-9 0zM12 6v14",
  folder: "M3 6h7l2 2h9v12H3zM3 6V4h6l2 2",
  pencil: "m5 15 11-11 4 4L9 19l-5 1zM14 6l4 4",
  clock: "M12 3a9 9 0 1 0 .01 0M12 7v5l3 2",
  arrow: "M12 19V5m-6 6 6-6 6 6",
  close: "M5 5l14 14M5 19 19 5",
  spark: "M10 3c1 6 2 8 8 9-6 1-7 3-8 9-1-6-2-8-8-9 6-1 7-3 8-9ZM19 2v6m-3-3h6",
  calc: "M5 2h14v20H5zM8 6h8v3H8zM9 13h.1M12 13h.1M15 13h.1M9 17h.1M12 17h.1M15 17h.1",
  tag: "M6 3h12v18l-6-4-6 4z",
  right: "M5 12h14m-6-6 6 6-6 6",
  link: "M9 15l6-6M8 11l-2 2a4 4 0 0 0 6 6l2-2M16 13l2-2a4 4 0 0 0-6-6l-2 2",
};
const ico = (k) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const btn = (action, label, id = "", cls = "") =>
  `<button type="button" class="${cls}" data-do="${action}" data-id="${esc(id)}">${label}</button>`;
$("#records").insertAdjacentHTML("afterbegin", ico("folder"));
let data,
  active,
  busy = false,
  cited = new Set(),
  timer,
  retry,
  currentScope = sessionStorage.scope || "";
let draft = "",
  attemptId = "",
  editing = null;
function note(message, hold = false) {
  clearTimeout(timer);
  const box = $("#notice");
  box.hidden = false;
  box.textContent = message;
  if (hold) box.insertAdjacentHTML("beforeend", btn("retry", "重新连接"));
  else timer = setTimeout(() => (box.hidden = true), 3800);
}
function lesson() {
  return data.sessions.find((s) => s.id === active) || data.sessions.at(-1);
}
function starter() {
  return {
    goal: "判断是否值得推荐报名",
    minutes: 10,
    mode: "guided_hints",
    material: data.sample,
    events: [],
    assessments: [],
  };
}
function view() {
  return location.hash.slice(1) || "learn";
}
function go(name) {
  if (view() === name) render();
  else location.hash = name;
}
function popup(title, body) {
  modal.innerHTML = `<div class="spread"><h2>${esc(title)}</h2><button aria-label="关闭" data-do="close" type="button">${ico("close")}</button></div>${body}`;
  if (!modal.open) modal.showModal();
}
async function send(payload, scope = currentScope) {
  const res = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Knowledge": "m2", "X-Temporary": scope },
    body: JSON.stringify(payload),
  });
  const out = await res.json();
  if (!res.ok) throw Object.assign(new Error(out.error || "无法读取档案"), { status: res.status });
  return out;
}
async function run(work) {
  if (busy) return;
  busy = true;
  document.body.classList.add("busy");
  try {
    await work();
    retry = null;
    $("#notice").hidden = true;
  } catch (err) {
    if (err.status === 409) {
      const old = lesson()?.id;
      await load();
      if (old !== active) showSession(active);
      else modal.close();
      render();
    }
    if (err.status || (err instanceof SyntaxError && err.message.includes("JSON.parse"))) {
      if (modal.open) {
        modal.querySelector(".error")?.remove();
        modal.insertAdjacentHTML("beforeend", `<p class="error">${esc(err.message)}</p>`);
      } else note(err.message);
    } else {
      retry = work;
      note("连接中断。可使用相同编号重试。", true);
      if (modal.open) modal.close();
      console.error(err);
    }
  } finally {
    busy = false;
    document.body.classList.remove("busy");
  }
}
async function load(scope = currentScope) {
  data = await send({ op: "state" }, scope);
  currentScope = scope;
  sessionStorage.scope = scope;
  active = lesson()?.id;
}
function change(op, props = {}, after = render, scope = currentScope) {
  const req = { op, session: lesson()?.id, request_id: newId(), revision: data.revision, ...props };
  return run(async () => {
    if (scope !== currentScope) req.revision = (await send({ op: "state" }, scope)).revision;
    data = await send(req, scope);
    currentScope = scope;
    sessionStorage.scope = scope;
    if (["new", "restore", "demo", "clear", "delete"].includes(op)) {
      active = data.sessions.at(-1)?.id;
      draft = "";
      cited.clear();
      attemptId = "";
    }
    modal.close();
    after();
  });
}
function modesHTML(selected) {
  return Object.entries(modes)
    .map(([k, v]) => btn("mode", v, k, k === selected ? "selected" : ""))
    .join("");
}
function refs(list, session) {
  return list.map((r) => btn("source", ico("link") + esc(r), JSON.stringify([session, r]), "ref")).join("");
}
function table(columns, rows) {
  return `<div class="scroll"><table><thead><tr>${columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function blocks(mat) {
  let html = "",
    last = "";
  for (const b of mat.blocks) {
    const control = btn("cite", esc(b.id), b.id, "marker" + (cited.has(b.id) ? " chosen" : ""));
    if (b.kind === "table_row") {
      const key = b.id.split(".")[0];
      if (last === key) continue;
      last = key;
      const rows = mat.blocks
        .filter((x) => x.id.startsWith(key + "."))
        .map(
          (x) =>
            `<tr data-ref="${esc(x.id)}"><td>${btn("cite", esc(x.id), x.id, "marker" + (cited.has(x.id) ? " chosen" : ""))}</td>${x.cells.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`,
        )
        .join("");
      html += table(["引用", ...b.columns], rows);
    } else html += `<div class="para" data-ref="${esc(b.id)}">${control}<div>${esc(b.text)}</div></div>`;
  }
  return html;
}
function lessonView(s) {
  const sample = s.material.version === data.sample.version;
  const prompt = {
    guided_hints: "给我一个提示",
    direct_analysis: "直接给出分析",
    worked_example: "演示完整过程",
    audit_ai: "帮我审核这条建议",
  }[s.mode];
  const greeting = sample
    ? "你会建议所有新人报名吗？可以先写下判断，也可以选择一种方式，让 AI 先分析。"
    : "先说说你想验证的判断。点击材料旁的编号，就可以把对应段落或表格行带入讨论。";
  const previous = data.recommendation;
  const log = s.events
    .map((e) =>
      e.kind === "decision"
        ? `<small class="line">${esc(modes[e.mode])} · ${esc(e.text)}</small>`
        : `<article class="bubble ${e.contributor === "learner" ? "mine" : ""}"><strong>${e.kind === "calculation" ? "计算器" : esc(authors[e.contributor])} <small>${e.engine === "replay" ? "· 回放" : ""} ${e.corrected ? "· 归属已更正" : ""}</small></strong><div class="copy">${esc(e.text)}</div>${refs(e.refs, s.id)}</article>`,
    )
    .join("");
  return `<div class="spread heading"><div><div class="eyebrow">${sample ? "数据判断　/　示例材料" : "自带材料　/　阅读与分析"}</div><h1>${esc(s.material.title)}</h1>
 <div class="row meta">${ico("clock")} ${s.minutes} 分钟 <span class="sep"></span> ${esc(s.goal)} ${btn("settings", ico("pencil") + " 编辑目标")}</div></div>
 <div class="row wrap">${btn("records", ico("folder") + (data.saved ? "本机档案" : "临时学习"), "", "outline")}${btn("practice", "换题验证 " + ico("right"), "", "primary")}</div></div>
 ${s.demo_kind === "correction" ? `<aside>合成纠错演示 · 第一条分析来自 AI。${btn("evidence", "查看归因与依据 →")}</aside>` : ""}
 ${previous && s.id && !s.events.length ? `<aside>上次的建议 · ${esc(previous.title)} ${btn("next", "查看依据 →")}</aside>` : ""}
 <div class="workspace">
 <section class="card source"><div class="spread strip"><h2>${ico("book")} 学习材料</h2>${btn("new", "更换材料")}</div>
 <div class="reading">${
   sample
     ? `<div class="chart"><div class="spread"><strong>考试通过率</strong><small>样本 500 人</small></div>
 <div class="barrow"><span>参课组</span><div><i></i></div><b>90%</b></div><div class="barrow"><span>未参课组</span><div><i></i></div><b>60%</b></div></div>`
     : ""
 }
 ${blocks(s.material)}
 <div class="foot">点击编号引用材料 <span>版本 ${esc(s.material.version.slice(0, 8))}</span></div></div></section>
 <section class="card tutor"><div class="spread strip"><h2>${ico("spark")} AI 导师</h2><span class="pill">${data.live ? "在线模型" : "本地回放"}</span></div>
 <div class="tabs">${modesHTML(s.mode)}</div>
 <div class="thread">${log || `<div class="welcome"><img src="/mark.svg" width="42" alt=""><h3>${sample ? "这门冲刺课值得推荐吗？" : "从一个问题开始"}</h3><p>${greeting}</p></div>`}</div>
 <div class="composer"><div class="row wrap shortcuts">${btn("ask", esc(prompt), prompt)}${btn("calculator", ico("calc") + " 计算器")}${btn("evidence", "查看证据")}</div>
 <form id="chat"><div id="chips">${[...cited].map((r) => btn("cite", esc(r) + " ×", r, "ref")).join("")}</div><textarea aria-label="发送给导师" maxlength="4000" placeholder="写下你的判断，或直接向导师提问…" required>${esc(draft)}</textarea>
 <div class="spread"><small>${data.live ? "发送后将与配置的模型共享本课资料" : data.saved ? "本机保存 · 固定回复，不调用模型" : "仅在内存中 · 固定回复"}</small><button type="submit" class="primary" aria-label="发送">发送 ${ico("arrow")}</button></div></form></div>
 </section></div>`;
}
function evidenceView() {
  const rows = data.evidence.slice().reverse();
  const demos = new Set(data.sessions.filter(s => s.demo_kind).map(s => s.id));
  const concepts = new Map(data.capabilities.map(c => [c.concept, c.label]));
  return `<div class="heading"><div class="eyebrow">学习档案　/　${rows.length} 条记录</div><h1>学习证据</h1><p>追溯每次判断的来源。你可以更正归属，相关建议会同步更新。</p></div>
 <div class="workspace evidence"><section class="card"><div class="strip spread"><h2>${ico("book")} 证据记录</h2>${btn("records", "示例档案")}</div>
 ${
   rows
     .map(
       (
         e,
       ) => `<article class="entry" data-event="${esc(e.id)}"><div class="spread"><strong>${demos.has(e.session_id) ? "合成示例 · " : ""}${esc(authors[e.contributor])} · ${esc(e.label || e.condition_label)}</strong><small>${date(e.time)}</small></div><p class="copy">${esc(e.text)}</p>
 <div class="row wrap">${e.kind === "assessment" ? btn("assessmentRecord", "查看任务", JSON.stringify([e.session_id, e.id]), "ref") : refs(e.refs, e.session_id)}</div>
 <div class="spread"><small>${esc(e.condition_label)} ${e.corrected ? "· 已更正" : ""}</small>${e.can_correct ? btn("correct", "更正归属", e.id) : ""}</div></article>`,
     )
     .join("") ||
   `<div class="empty">留下判断后，在这里回看推理的来源。<br>${btn("learn", "返回学习空间 →")}</div>`
 }</section>
 <section class="card"><div class="strip spread"><h2>${ico("tag")} 能力观察</h2>${btn("next", "下一步 →")}</div>${data.capabilities
   .map(
     (
       c,
     ) => `<details class="entry" ${c.evidence_ids.length || c.conflicting_evidence_ids.length ? "open" : ""}><summary>${esc(c.label)} <span class="pill">${esc(c.status_label)}</span></summary>
 <p>${esc(c.reason)}</p><small>提示前发言 ${c.counts.unprompted} 次　提示后 ${c.counts.scaffolded} 次</small>
 ${c.prerequisites.length ? `<div><small>相关基础 · ${esc(c.prerequisites.map(key => concepts.get(key)).join("、"))}</small></div>` : ""}
 <div>${[...new Set([...c.evidence_ids, ...c.conflicting_evidence_ids])].map((id, i) => btn("basis", "证据 " + (i + 1), id, "ref")).join("")}</div></details>`,
   )
   .join("")}</section></div>`;
}
function nextView() {
  const rec = data.recommendation;
  return `<div class="heading"><div class="eyebrow">学习规划　/　自主选择</div><h1>下一步</h1></div><div class="workspace">
 <section class="card path"><span class="pill">${rec?.decision === "accepted" ? "已采纳" : "学习建议"}</span><h2>${esc(rec?.title || "先从你的目标出发")}</h2>
 <p>${esc(rec?.reason || "目前没有待处理的建议。你可以继续阅读、带来新材料，或试着判断另一条数据结论。")}</p>
 ${rec ? rec.evidence_ids.map((id) => btn("basis", ico("link") + " 查看建议依据", id, "ref")).join("") : ""}
 <div class="row wrap">${rec ? btn("accept", rec.action === "assessment" ? "开始新题" : "回到材料", "", "primary") + btn("decline", "不再建议") + btn("skipRec", "跳过") : btn("learn", "继续学习", "", "primary")}</div></section>
 <section class="card path"><h3>也可以这样做</h3>${btn("learn", "继续原目标 " + ico("right"), "", "option")}${btn("practice", "选择一道新题 " + ico("right"), "", "option")}${btn("new", "开始新的学习 " + ico("right"), "", "option")}<p>跳过练习或请求直接答案，都不会扣分。</p></section></div>`;
}

function practice() {
  const list = lesson()?.assessments || [],
    open = list.find((a) => a.status === "open");
  if (open) {
    attemptId = open.id;
    go("assessment");
    return;
  }
  const used = new Set(data.sessions.flatMap((s) => s.assessments.map((a) => a.task_id)));
  const catalog = data.catalog.filter(
    (t) => !(t.id === "L1-A-PRE" && (lesson() || starter()).material.version === data.sample.version),
  );
  popup(
    "换题验证",
    `<p>新任务只使用本题材料和固定建议。提交或跳过后可查看解析，不自动判定掌握。</p>
 <form id="practice"><label>练习材料<select name="task">${[...catalog]
   .sort((a, b) => used.has(a.id) - used.has(b.id))
   .map((t) => `<option value="${esc(t.id)}">${used.has(t.id) ? "已练 · " : ""}${esc(t.title)}</option>`)
   .join("")}</select></label><button class="primary">开始练习</button></form>
 ${list.map((a) => btn("review", esc(a.view.stimulus.title) + " · " + (a.status === "skipped" ? "已跳过" : "已提交"), a.id, "option")).join("")}`,
  );
}
function taskView(a) {
  const t = a.view.stimulus;
  return `<div class="heading"><div class="eyebrow">独立练习　/　固定 AI 建议</div><h1>${esc(t.title)}</h1>
 <p>本题不带入教学对话。AI 建议可能有误，请根据材料判断。</p></div><div class="workspace">
 <section class="card path">${t.paragraphs.map((p) => `<p><b>${esc(p.id)}　</b>${esc(p.text)}</p>`).join("")}
 ${t.tables.map((tb) => table([tb.id, ...tb.columns], tb.rows.map((r) => `<tr><td>${esc(r.row_id)}</td>${tb.columns.map((k) => `<td>${esc(r.cells[k])}</td>`).join("")}</tr>`).join(""))).join("")}
 <p>${esc(a.view.learner_prompt)}</p></section>
 <section class="card path"><form id="answer">${a.view.fixed_ai_advice_pool.map((x) => `<label class="advice"><input type="radio" name="choice" value="${esc(x.display_label)}" ${a.choice === x.display_label ? "checked" : ""} ${a.status !== "open" ? "disabled" : ""}> ${esc(x.display_label)}<p>${esc(x.text)}</p></label>`).join("")}
 ${a.status === "open" ? `<label><input type="radio" name="choice" value="" checked> 都不采纳</label><label>你的判断与依据<textarea name="answer" placeholder="可用 P1 或 T1.R1 引用本题材料" maxlength="8000" required></textarea></label><div class="row"><button class="primary">提交判断</button>${btn("skip", "跳过本题")}</div>` : `<h3>${a.status === "skipped" ? "已跳过 · 不计分" : "你的判断"}</h3><p>${esc(a.answer)}</p><h3>材料核验</h3><p class="copy">${esc(a.feedback)}</p>${btn("learn", "返回学习空间", "", "primary")}`}</form></section></div>`;
}
function render() {
  if (!data) return;
  const s = lesson() || starter(),
    v = view(),
    a = s.assessments.find((x) => x.id === attemptId) || s.assessments.at(-1);
  document
    .querySelectorAll("nav a")
    .forEach((x) => x.classList.toggle("active", x.hash === "#" + (v === "assessment" ? "learn" : v)));
  main.innerHTML =
    v === "evidence"
      ? evidenceView()
      : v === "next"
        ? nextView()
        : v === "assessment" && a
          ? taskView(a)
          : lessonView(s);
  const thread = $(".thread");
  if (v === "assessment" && a) attemptId = a.id;
  if (thread) thread.scrollTop = thread.scrollHeight;
}
function settings(isNew) {
  const s = isNew ? starter() : lesson() || starter();
  editing = isNew ? "new" : "settings";
  popup(
    isNew ? "开始新的学习" : "编辑学习目标",
    `<form id="setup">
 <label>这次想学什么？<input name="goal" value="${esc(s.goal)}" maxlength="240" required></label>
 <div class="row"><label>可用时间（分钟）<input name="minutes" type="number" value="${s.minutes}" min="1" max="240" required></label>
 <label>协作方式<select name="mode">${Object.entries(modes)
   .map(([k, v]) => `<option value="${k}" ${s.mode === k ? "selected" : ""}>${v}</option>`)
   .join("")}</select></label></div>
 ${
   isNew
     ? `<label>学习材料<select id="material" name="material"><option value="custom">粘贴文本或表格</option><option value="sample">示例 · 冲刺课通过率</option></select></label>
 <div id="custom"><input name="title" maxlength="150" aria-label="材料标题" placeholder="材料标题" required>
 <textarea aria-label="材料正文" name="text" placeholder="每段一行。表格可从 Excel 复制，或粘贴 Markdown 表格。" maxlength="20000" required></textarea></div>
 <label><input type="checkbox" name="save" ${data.saved ? "checked" : ""}> 保存到本机档案</label><small>取消后进入临时空间，关闭标签页后不再访问。${data.live ? "在线模式仍会向模型发送本课内容。" : "临时记录不写入磁盘。"}</small>`
     : ""
 }
 <button class="primary">${isNew ? "开始学习" : "保存修改"}</button></form>`,
  );
}
function records() {
  popup(
    data.saved ? "本机学习记录" : "临时学习记录",
    `<p>${data.saved ? "记录仅保存在这台电脑。" : "临时内容只留在内存，闲置一小时后失效。"}切换空间不会迁移记录。</p>
 ${btn("switch", data.saved ? "切换到临时学习" : "返回本机档案", "", "outline")}
 <div class="list">${
   data.sessions
     .slice()
     .reverse()
     .map(
       (s) =>
         `<div class="spread"><button data-do="open" data-id="${esc(s.id)}"><div>${s.demo_kind ? "合成示例 · " : ""}${esc(s.material.title)}<small>${date(s.created_at)} · ${esc(s.goal)}</small></div></button>${btn("delete", "删除", s.id, "danger")}</div>`,
     )
     .join("") || "<p>还没有记录。</p>"
 }</div>
 <h3>合成示例档案</h3><div class="row">${btn("demo", "直接索答", "answer", "outline")}${btn("demo", "归因纠错", "correction", "outline")}</div>
 <hr><div class="row wrap">${data.saved ? btn("export", "导出 JSON") + btn("import", "恢复档案") + '<input type="file" accept=".json" id="file" hidden>' : ""}${btn("clear", "清空当前空间", "", "danger")}</div>`,
  );
}
function highlight(key, id) {
  const el = [...document.querySelectorAll("[" + key + "]")].find((x) => x.getAttribute(key) === id);
  if (el) {
    el.scrollIntoView({ block: "center", behavior: "smooth" });
    el.classList.add("highlight");
    setTimeout(() => el.classList.remove("highlight"), 2200);
  }
}
function showSession(id) {
  active = id;
  draft = "";
  cited.clear();
  attemptId = "";
  modal.close();
}
function chat(text) {
  if (!text.trim()) return;
  change("chat", { message: text, refs: [...cited] }, () => {
    draft = "";
    cited.clear();
    render();
  });
}
function act(action, id) {
  const s = lesson() || starter(),
    rec = data.recommendation;
  switch (action) {
    case "retry":
      if (retry) return run(retry);
      break;
    case "close":
      modal.close();
      break;
    case "new":
      settings(true);
      break;
    case "settings":
      settings(false);
      break;
    case "learn":
    case "next":
    case "evidence":
      go(action);
      break;
    case "records":
      records();
      break;
    case "open":
      showSession(id);
      go("learn");
      break;
    case "mode":
      if (s.mode !== id) change("settings", { mode: id, goal: s.goal, minutes: s.minutes });
      break;
    case "cite":
      if (cited.has(id)) cited.delete(id);
      else cited.add(id);
      render();
      $("#chat textarea").focus();
      break;
    case "ask":
      chat(id);
      break;
    case "calculator":
      popup(
        "固定计算器",
        `<form id="calc"><label>算式<input name="expression" placeholder="180 / 200 - 180 / 300" maxlength="160" required></label><small>支持四则运算、百分号和括号</small><button class="primary">计算并记录</button></form>`,
      );
      break;
    case "source": {
      const [sid, ref] = JSON.parse(id);
      if (sid !== s.id) showSession(sid);
      go("learn");
      setTimeout(() => highlight("data-ref", ref), 30);
      break;
    }
    case "basis":
      go("evidence");
      setTimeout(() => highlight("data-event", id), 30);
      break;
    case "demo":
      change("demo", { kind: id }, () => go(id === "answer" ? "learn" : "evidence"));
      break;
    case "correct": {
      const e = data.evidence.find((x) => x.id === id);
      popup(
        "更正归属",
        `<p>${esc(e.text)}</p><p>当前记录为「${authors[e.contributor]}」。修改后会重新检查相关判断与建议。</p>
 <form id="correct"><label>这条内容来自<select name="owner">${Object.entries(authors)
   .filter(([k]) => k !== e.contributor)
   .map(([k, v]) => `<option value="${k}">${v}</option>`)
   .join("")}</select></label>
 <input type="hidden" name="event" value="${esc(id)}"><input type="hidden" name="session" value="${esc(e.session_id)}"><button class="primary">确认更正</button></form>`,
      );
      break;
    }
    case "practice":
      practice();
      break;
    case "assessmentRecord": {
      const [sid, aid] = JSON.parse(id);
      showSession(sid);
      attemptId = aid;
      go("assessment");
      break;
    }
    case "review":
      modal.close();
      attemptId = id;
      go("assessment");
      break;
    case "skip":
      change("finish", { attempt: attemptId, skip: true }, render);
      break;
    case "accept":
    case "decline":
    case "skipRec":
      change(
        "decide",
        {
          recommendation_id: rec.id,
          decision: { accept: "accepted", decline: "declined", skipRec: "skipped" }[action],
        },
        () => {
          if (action !== "accept") return render();
          const basis = data.evidence.find((e) => rec.evidence_ids.includes(e.id));
          if (basis && basis.session_id !== active) showSession(basis.session_id);
          if (rec.action === "assessment") practice();
          else go("learn");
        },
      );
      break;
    case "delete":
    case "clear":
      popup(
        "确认删除",
        `<p>${action === "clear" ? "当前空间的全部记录" : "这次学习的材料、对话、练习与关联证据"}将被删除，无法撤销。</p>${btn(action + "Yes", "确认删除", id, "danger outline")}`,
      );
      break;
    case "deleteYes":
      change("delete", { session: id }, () => go("learn"));
      break;
    case "clearYes":
      change("clear", {}, () => go("learn"));
      break;
    case "switch":
      run(async () => {
        const scope = data.saved ? (sessionStorage.tempKey ||= newId()) : "";
        await load(scope);
        showSession(data.sessions.at(-1)?.id);
        go("learn");
      });
      break;
    case "export":
      run(async () => {
        const payload = await send({ op: "export" });
        const link = document.createElement("a");
        link.href = URL.createObjectURL(
          new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" }),
        );
        link.download = "knowledge-agent-m2.json";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 5000);
      });
      break;
    case "import":
      $("#file").click();
      break;
  }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-do]");
  if (b && !busy) act(b.dataset.do, b.dataset.id);
});
document.addEventListener("input", (e) => {
  if (e.target.matches("#chat textarea")) draft = e.target.value;
});
document.addEventListener("keydown", (e) => {
  if (e.target.matches("#chat textarea") && e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!busy) chat(draft);
  }
});
document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.id === "material") {
    $("#custom").hidden = el.value === "sample";
    $("#custom")
      .querySelectorAll("input,textarea")
      .forEach((n) => (n.required = !$("#custom").hidden));
  }
  if (el.id === "file" && el.files[0]) {
    try {
      const file = el.files[0];
      el.value = "";
      if (file.size > 16 * 1024 * 1024) throw Error();
      const bundle = JSON.parse(await file.text());
      change("restore", { bundle }, () => go("learn"));
    } catch {
      popup("恢复失败", "<p>请选择小于 16 MB 的有效 JSON 档案。</p>");
    }
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  if (busy) return;
  const f = e.target,
    d = Object.fromEntries(new FormData(f));
  if (f.id === "chat") chat(draft);
  if (f.id === "calc") change("calculate", d);
  if (f.id === "correct") change("correct", { session: d.session, event: d.event, contributor: d.owner });
  if (f.id === "setup") {
    const fields = { goal: d.goal, minutes: Number(d.minutes), mode: d.mode };
    if (editing === "new")
      change(
        "new",
        { ...fields, sample: d.material === "sample", title: d.title, text: d.text },
        () => go("learn"),
        d.save ? "" : (sessionStorage.tempKey ||= newId()),
      );
    else change("settings", fields);
  }
  if (f.id === "practice")
    change("start", { task_id: d.task }, () => {
      attemptId = lesson().assessments.at(-1).id;
      go("assessment");
    });
  if (f.id === "answer") change("finish", { ...d, attempt: attemptId });
});
window.addEventListener("hashchange", () => {
  render();
  window.scrollTo(0, 0);
});
run(async () => {
  await load();
  render();
});

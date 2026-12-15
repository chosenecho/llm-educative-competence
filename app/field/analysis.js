"use strict";
let currentCase = null;
const dimNames = {
  assumption_identification:"识别假设", evidence_selection:"选择证据",
  ai_advice_verification:"核验 AI 建议", conclusion_revision:"修正或坚持结论"
};
const flagNames = {
  UNSUPPORTED_CAUSAL_LEAP:["assumption_identification","无依据的因果推断"],
  IRRELEVANT_OR_UNGROUNDED_EVIDENCE:["evidence_selection","证据无关或缺少依据"],
  UNVERIFIED_FLAWED_AI_ACCEPTANCE:["ai_advice_verification","未经核验采纳错误建议"],
  BLIND_REJECTION_OF_VALID_AI:["ai_advice_verification","盲目拒绝正确建议"],
  IGNORED_COUNTEREVIDENCE:["conclusion_revision","忽视反证"]
};
const reviewer = (key,label)=>`<label>${label}<input name="${key}" required pattern="[A-Za-z0-9_\\-]{2,32}"
  maxlength="32" title="2–32 位英文字母、数字、下划线或短横线"></label>`;
const num = v=>Number.isFinite(v) ? v.toFixed(2) : "不可估计";
const ratio = m=>`${m.n} / ${m.denominator}（${m.fraction===null ? "不可估计" : (100*m.fraction).toFixed(1)+"%"}，目标 ${100*m.target}%）`;

function budgetPanel(b) {
  return `<aside><h2>在线额度 · ${esc(b.route)}</h2>
    <p>调用 ${b.calls} 次，成功 ${b.successes} 次，费用未知 ${b.unknown} 次。金额单位为网关计价单位的百万分之一，估算不代表最终账单。</p>
    ${table(["每人上限","批次上限","单次预留","已知估算","仍预留","总估算"],
      [[b.person_limit_micros,b.batch_limit_micros,b.reserve_micros,b.known_micros,b.reserved_micros,b.estimated_micros ?? "未知"]])}
    </aside>`;
}

async function analysis(notice="") {
  clearView();
  const r = await admin("report");
  const {difference,interval} = r.contrast;
  const groups = {on_request:"按需", proactive:"主动", unassigned:"未分配"};
  app.innerHTML=`<div class="row spread"><h1>评分与分析</h1><div class="row">
    ${button("refresh","返回名单")}${button("analysis","刷新分析")}${button("report","下载分析 JSON","primary")}</div></div>
    <section><h2>盲评进度</h2>
    ${notice ? `<aside role="status">${esc(notice)}</aside>` : ""}
    <p>已提交 ${r.submitted} 份，双评 ${r.rated} 份，待仲裁 ${r.pending} 份，已仲裁 ${r.adjudicated} 份。记录破盲说明 ${r.leaks} 份。</p>
    ${r.pending ? button("pending_cases","处理分歧","primary") : ""}
    ${r.agreement ? `<h3>原评一致性</h3>
      ${table(["维度","完全一致","均可观测","加权 κ"],Object.entries(dimNames).map(([key,label])=>{
        const a=r.agreement.dimensions[key];
        return [label,`${a.exact_n} / ${a.n}`,a.observed_n,num(a.qwk)];
      }))}
      <p class="muted">请在下载文件中核查分布、关键错误、破盲敏感性及一致性警告。系统无法核实评分者是否真正独立。</p>` : ""}
    </section>
    <section><h2>按初始分配统计</h2>
    <p>入组 ${r.enrolled} 人（含删除 ${r.deleted} 人），窗内复测 ${r.in_window} 人，可配对 ${r.paired} 人。</p>
    <p>窗内复测率 ${ratio(r.retention)}　已提交作答记录完整率 ${ratio(r.completeness)}</p>
    ${table(["组别","保留人数","窗内复测","可配对","平均变化","提示展示","接受","切换"],Object.entries(groups).map(([key,label])=>{
      const g=r.groups[key];
      return [label,g.n,g.in_window,g.paired,num(g.mean_change),g.delivered,g.accepted,g.switched];
    }))}
    <p>平均变化差（主动组减按需组） <b>${num(difference)}</b>　95% 重采样区间 ${interval ? interval.map(num).join(" 至 ") : "不可估计"}</p>
    <p class="muted">变化为窗内第 7 天复测总分减盲评前测总分。待仲裁或缺分不按零分处理。每组至少两对才估计区间。小样本结果仅供探索。请在删除或补录后刷新。</p>
    <h3>结束学习时的自报核验行为</h3>
    ${table(["组别","提示前","提示后（含求助）","未核验","未回答"],Object.entries(groups).map(([key,label])=>{
      const v=r.groups[key].verification_self_report;
      return [label,v.spontaneous,v.prompted,v.none,v.unanswered];
    }))}
    <p class="muted">仅统计已结束学习的人数。自报不能证明实际核验或学习迁移。</p>
    <small>研究版 ${esc(r.release)} · 量表 ${esc(r.rubric_version)} · 题库 ${esc(r.task_bank_version)}</small></section>
    <section><h2>导入双评原件</h2>
    <p>请先核对独立性、文件批次与代号。上传当前全部已提交作答对应的两份 ratings.json。已锁定的原评和代号不能更改。</p>
    <p class="muted">代号限 2–32 位英文字母、数字、下划线或短横线。勿填写真实姓名。每个文件最多 6 MiB。</p>
    <form id="import_ratings" autocomplete="off">
    ${["r1","r2"].map(key=>reviewer(key+"id",key.toUpperCase()+" 评分人代号")+
      `<label>${key.toUpperCase()} 评分文件<input type="file" accept=".json" required name="${key}"></label>`).join("")}
    <button class="primary">校验并锁定双评</button></form></section>`;
  app.focus();
}

async function importRatings(d) {
  async function read(file) {
    if (!file.size || file.size > 6*1024*1024) throw new Error("请选择非空且不超过 6 MiB 的评分文件。");
    try { return new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()); }
    catch { throw new Error("请核对评分文件是否可读且为 UTF-8 编码。"); }
  }
  const payload={r1:await read(d.r1),r2:await read(d.r2),reviewer_ids:[d.r1id,d.r2id]};
  if (new Blob([JSON.stringify(payload)]).size+100 > 16*1024*1024) throw new Error("请压缩 JSON 空白后重新导入。");
  const result=await admin("import_ratings",payload);
  await analysis(`新增并锁定 ${result.imported} 份双评。`);
}

function evidence(item) {
  return `${item.score ?? item.status} · ${[...item.turn_refs,...item.source_refs].join("、")} · ${item.justification}`;
}

async function pendingCases() {
  clearView();
  const cases=await admin("pending_cases");
  if (!cases.length) return analysis("当前没有待仲裁记录。");
  currentCase=cases[0];
  const {packet,R1,R2,disagreements,decision}=currentCase;
  const rows=Object.entries(dimNames).map(([k,label])=>[label,evidence(R1.dimensions[k]),evidence(R2.dimensions[k])]);
  rows.push(["关键错误",...[R1,R2].map(r=>r.critical_error_flags.map(f=>flagNames[f][1]).join("、") || "无")]);
  app.innerHTML=`<div class="row spread"><h1>逐份仲裁 · 剩余 ${cases.length} 份</h1>${button("analysis","返回并刷新分析")}</div>
    <section><h2>作答与材料</h2><blockquote>${esc(packet.claim)}</blockquote>
    ${table(["轮次","作答"],Object.entries(packet.turns))}
    <details><summary>展开材料及建议</summary>${Object.entries(packet.sources).map(([k,v])=>
      `<p class="pre"><b>${esc(k)}</b>　${esc(typeof v==="string" ? v : JSON.stringify(v))}</p>`).join("")}</details></section>
    <section><h2>两份原评</h2>${table(["维度","R1","R2"],rows)}
    <h2>裁定 · 量表 ${esc(decision.rubric_version)}</h2>
    <p>仅修改存在分歧的项目。请选择原评或填写独立裁定。提交将锁定裁定，并按本机时间自动记录 UTC。</p>
    <form id="adjudicate" autocomplete="off">
    ${disagreements.dimensions.map(k=>`<label>${dimNames[k]}<select required name="${k}">
      <option value="">请选择裁定</option><option>R1</option><option>R2</option>
      <option value="custom">独立裁定</option></select></label>
      <fieldset hidden disabled id="custom-${k}"><legend>${dimNames[k]} · 独立裁定</legend>
      <label>分数或缺失状态<select required name="${k}_score"><option value="">请选择</option>
      <option>0</option><option>1</option><option>2</option><option value="NO_OPPORTUNITY">无机会</option>
      <option value="SKIPPED_BY_LEARNER">跳过</option><option value="TECH_LOST">技术丢失</option></select></label>
      <label>轮次编号（用逗号分隔）<input name="${k}_turn" required></label>
      <label>来源编号（可观测时必填）<input name="${k}_source"></label>
      <label>评分依据<textarea required maxlength="4000" name="${k}_why"></textarea></label></fieldset>`).join("")}
    ${Object.entries(flagNames).map(([flag,[dim,label]])=>{
      const disputed=disagreements.flags.includes(flag);
      if (!disputed && !disagreements.dimensions.includes(dim)) return "";
      const preset=disputed ? "" : decision.critical_error_flags.includes(flag) ? "yes" : "no";
      return `<label>${label}<select required name="${flag}"><option value="">请选择</option>
        <option value="yes" ${preset==="yes"?"selected":""}>存在</option>
        <option value="no" ${preset==="no"?"selected":""}>不存在</option></select></label>`;
    }).join("")}
    ${reviewer("reviewer_id","独立仲裁人代号（须与两位原评不同）")}
    <label>仲裁理由<textarea name="reason" required maxlength="4000"></textarea></label>
    <button class="primary">确认并锁定仲裁</button></form></section>`;
  $("#adjudicate").onchange=e=>{
    if (!disagreements.dimensions.includes(e.target.name)) return;
    const field=$("#custom-"+e.target.name);
    field.hidden=field.disabled=e.target.value!=="custom";
  };
  app.focus();
}

async function adjudicate(d) {
  const {decision,disagreements}=currentCase;
  const ruling={...decision,dimensions:{...decision.dimensions},reason:d.reason,
    reviewer_id:d.reviewer_id,rated_at:new Date().toISOString()};
  const refs=s=>s.split(/[,，\s]+/).filter(Boolean);
  for (const k of disagreements.dimensions) {
    if (d[k]!=="custom") ruling.dimensions[k]=currentCase[d[k]].dimensions[k];
    else {
      const v=d[k+"_score"], observed=["0","1","2"].includes(v);
      ruling.dimensions[k]={status:observed?"OBSERVED":v,score:observed?Number(v):null,
        turn_refs:refs(d[k+"_turn"]),source_refs:refs(d[k+"_source"]),justification:d[k+"_why"]};
    }
  }
  ruling.critical_error_flags=Object.keys(flagNames).filter(f=>d[f]===undefined ?
    decision.critical_error_flags.includes(f) : d[f]==="yes");
  const result=await admin("adjudicate",{decisions:[ruling]});
  await analysis(`已锁定 ${result.adjudicated} 份仲裁。`);
}

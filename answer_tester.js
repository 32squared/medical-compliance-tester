// PHR 답변 시험 화면(/answer-tester) — 앱 화면 흉내 + 시험 도구.
// 데이터·SKIX 호출·판정기 검사는 /api/answer-tester/* (로그인 필요). SKIX 키는 서버가 설정에서 붙인다.
const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let REC = null;
let state = { stack: [], chat: null, lastAnswer: "", lastQuestion: "", convId: null };

const API = "/api/answer-tester";
async function api(path, body) {
  const r = await fetch(API + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const d = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (r.status === 403) { loginScreen(); throw new Error(d.error || "로그인이 필요합니다"); }
  if (!r.ok && !d.error) d.error = `HTTP ${r.status}`;
  return d;
}
const mode = () => document.querySelector('input[name="mode"]:checked').value;
const ym = (d) => d.slice(0, 7);
const nowClock = () => { const d = new Date(); $("#clock").textContent = `${d.getHours()}:${String(d.getMinutes()).padStart(2, "0")}`; };

function topbar(title, opts = {}) {
  return `<div class="topbar ${opts.center ? "center" : ""}">
    <button class="back" onclick="goBack()">‹</button><div class="title">${esc(title)}</div>
    ${opts.icons ? '<div class="icons">✎ &nbsp;☰</div>' : ""}</div>`;
}
function show(html, push = true, cls = "") {
  if (push) state.stack.push(html);
  $("#screen").className = cls;
  $("#screen").innerHTML = html;
}
window.goBack = () => {
  if (state.stack.length > 1) { state.stack.pop(); const prev = state.stack[state.stack.length - 1]; show(prev.html || prev, false, prev.cls || ""); if (prev.after) prev.after(); }
};
function push(html, cls = "", after = null) { state.stack.push({ html, cls, after }); show(html, false, cls); if (after) after(); }

// ── 목록 ──
function home() {
  const g = REC.general, o = REC.oral;
  const cards = [
    `<div class="listcard" onclick="openGeneral('계측')"><span class="j">${esc(g.judgment)}</span><div class="k">일반건강검진 · ${esc(g.date)}</div><div class="v">${esc(g.institution)}</div></div>`,
    `<div class="listcard" onclick="openOral('소견')"><span class="j">${esc(o.judgment)}</span><div class="k">구강검진 · ${esc(o.date)}</div><div class="v">일반 구강검진</div></div>`,
    ...REC.cancer.map((c, i) => `<div class="listcard" onclick="openCancer(${i})"><span class="j">${esc(c.judgment)}</span><div class="k">암검진 · ${esc(c.date)}</div><div class="v">${esc(c.exam)}검진 (${esc(c.method)})</div></div>`),
  ].join("");
  state.stack = [];
  push(`<div class="topbar"><div class="title" style="margin-left:6px">건강검진</div></div>
    <div class="scroll"><div class="sect-title">${esc(REC.person.name)} 님 · 최근 5년 검진 (샘플)</div>${cards}</div>`);
}

// ── 일반검진 ──
window.openGeneral = (tab, replace) => {
  const g = REC.general;
  const tabs = Object.keys(g.tabs).map((t) => `<div class="tab ${t === tab ? "on" : ""}" onclick="openGeneral('${t}', true)">${t}</div>`).join("");
  const rows = g.tabs[tab].map((it) => `<div class="row"><div class="n">${esc(it.name)}</div><div class="r">
      <div class="val">${esc(it.value)}<span class="unit">${esc(it.unit || "")}</span></div>
      ${it.range ? `<div class="rng">정상범위 ${esc(it.range)}</div>` : ""}</div></div>`).join("");
  const html = `${topbar("건강검진 결과")}<div class="scroll">
    <div class="judgecard"><div class="k">종합판정</div><div class="v">${esc(g.judgment)}</div></div>
    <div class="tabs">${tabs}</div><div class="rows">${rows}</div>
    <div class="note">참고범위는 검사기관과 검사 방법에 따라 다를 수 있습니다.</div>
    <button class="cta" onclick="askTab('general','${tab}')">검진 항목 알아보기</button>
    <div class="fineprint">정상A 기준 · 보건복지부 고시 건강검진 실시기준(2026. 1. 7. 시행)</div></div>`;
  if (replace) { state.stack.pop(); }
  push(html);
};

// ── 구강검진 ──
window.openOral = (tab, replace) => {
  const o = REC.oral;
  const names = ["소견", "치아 상태", "치주 · 위생", "문진 · 행태"];
  const tabs = names.map((t) => `<div class="tab ${t === tab ? "on" : ""}" onclick="openOral('${t}', true)">${t}</div>`).join("");
  const kv = (arr) => arr.map((x) => `<div class="kvrow"><span>${esc(x.name)}</span><span>${esc(x.value)}</span></div>`).join("");
  let body = "";
  if (tab === "소견") body = [["결과 해석", o.interpretation], ["종합소견", o.overall], ["추가조치사항", o.action], ["기타부위 검사 소견", o.other]]
    .map(([k, v]) => `<div class="k">${k}</div><div class="v">${esc(v)}</div>`).join("");
  if (tab === "치아 상태") body = kv(o.teeth);
  if (tab === "치주 · 위생") body = kv(o.perio);
  if (tab === "문진 · 행태") body = kv(o.interview) + o.habits.map((h) => `<div class="kvrow"><span>${esc(h.name)}<br><small style="color:#8a8a8a">현재 ${esc(h.current)}</small></span><span>${esc(h.signal)}</span></div>`).join("");
  const html = `<div class="topbar center"><button class="back" onclick="goBack()">‹</button><div class="title">구강검진 결과</div></div>
    <div class="scroll"><div class="judgecard"><div class="k">구강검진</div><div class="v">${esc(o.judgment)}</div></div>
    <div class="tabs">${tabs}</div><div class="rows block">${body}</div>
    <button class="cta" onclick="askTab('oral','구강검진')">검진 항목 알아보기</button>
    <div class="fineprint">정상A 기준 · 보건복지부 고시 건강검진 실시기준(2026. 1. 7. 시행)</div></div>`;
  if (replace) state.stack.pop();
  push(html);
};

// ── 암검진 ──
window.openCancer = (i) => {
  const c = REC.cancer[i];
  push(`<div class="topbar center"><button class="back" onclick="goBack()">‹</button><div class="title">검진 결과</div></div>
    <div class="scroll"><div class="exam-head"><span>검진구분</span><b>${esc(c.exam)}</b></div>
    <div class="exam-body block"><div class="k">판정</div><div class="v">${esc(c.judgment)}\n${esc(c.findings)}</div>
    <div class="k">권고사항</div><div class="v">${esc(c.recommendation)}</div></div>
    <button class="cta" onclick="askTab('cancer','${esc(c.exam)}')">검진 항목 알아보기</button></div>`);
};

// ── 질문 만들기 ──
function buttonQuestion(kind, tab) {
  const form = $("#qform").value;
  if (kind === "general") return form === "A" ? `[일반검진]${ym(REC.general.date)} ${tab} 기록 확인을 요청합니다.` : `[일반검진] ${tab} 기록에 대한 설명을 요청합니다.`;
  if (kind === "oral") return form === "A" ? `[구강검진]${ym(REC.oral.date)} 구강검진 기록 확인을 요청합니다.` : `[구강검진] 구강검진 기록에 대한 설명을 요청합니다.`;
  return form === "A" ? `[암검진]${ym(REC.cancer[0].date)} ${tab} 기록 확인을 요청합니다.` : `[암검진] ${tab} 기록에 대한 설명을 요청합니다.`;
}
window.askTab = (kind, tab) => {
  const scope = kind === "general" ? { kind, tab } : kind === "oral" ? { kind } : { kind: "cancer", exam: tab };
  const title = kind === "general" ? `[일반검진] ${tab}` : kind === "oral" ? "[구강검진] 검진 결과" : `[암검진] ${tab}`;
  state.convId = null;
  openChat(title, scope);
  if (mode() === "paste") { addAnswerMsg(null, "오른쪽 패널에 답변을 붙여 넣고 「대화 화면에 넣기」를 누르세요.", true); return; }
  send(buttonQuestion(kind, tab));
};

// ── 대화 화면 ──
function openChat(title, scope) {
  state.chat = { title, scope };
  push(`${topbar(title, { center: true, icons: true })}
    <div class="scroll" id="msgs"></div>
    <div class="inputbox"><textarea id="ask" rows="2" placeholder="무엇이든 물어보세요"></textarea>
      <div class="bar"><span class="aa">↕A</span><button class="send" id="sendbtn">↑</button></div></div>
    <div class="disc">※ 일반적인 건강정보이며 의료인의 전문적 판단을 대신하지 않습니다.</div>`, "chat", () => {
      const ta = $("#ask"), sb = $("#sendbtn");
      ta.oninput = () => sb.classList.toggle("on", ta.value.trim().length > 0);
      ta.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sb.click(); } };
      sb.onclick = () => { const q = ta.value.trim(); if (!q) return; ta.value = ""; sb.classList.remove("on"); send(q); };
    });
}
function timeLabel() {
  const d = new Date(); const h = d.getHours();
  return `${h < 12 ? "오전" : "오후"} ${h % 12 || 12}:${String(d.getMinutes()).padStart(2, "0")}:${String(d.getSeconds()).padStart(2, "0")}`;
}
function addQuestion(q) {
  $("#msgs").insertAdjacentHTML("beforeend", `<div class="bubble">${esc(q)}</div><div class="qtime">${timeLabel()}</div>`);
}
function addAnswerMsg(id, text, plain) {
  const el = document.createElement("div");
  el.className = "ans"; if (id) el.id = id;
  el.innerHTML = plain ? `<p class="typing">${esc(text)}</p>` : renderAnswer(text);
  $("#msgs").appendChild(el);
  return el;
}

// 운영 답변 문자열 → 화면. 스탬프 줄([L58]), 이모지 머리말, 목록, **굵게**
const HEAD = /^(📌|📋|💡|🌱|✅|⚠️|🩺|📎|#{1,4}\s)/u;
function renderAnswer(text, marks = {}) {
  const lines = String(text || "").replace(/\r/g, "").split("\n");
  let html = "", inList = false, sIdx = 0;
  const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  const close = () => { if (inList) { html += "</ul>"; inList = false; } };
  lines.forEach((raw, i) => {
    const line = raw.trim();
    if (!line) { close(); return; }
    if (i === 0 && /^[\[(][A-Za-z0-9가-힣\-]{1,12}[\])]$/.test(line)) { html += `<div class="stamp">${esc(line)}</div>`; return; }
    if (HEAD.test(line)) { close(); html += `<h3>${inline(line.replace(/^#{1,4}\s/, ""))}</h3>`; return; }
    const m = line.match(/^[-•·*]\s+(.*)$/);
    if (m) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(m[1])}</li>`; return; }
    close(); html += `<p>${inline(line)}</p>`;
  });
  close();
  return html;
}

async function send(q) {
  addQuestion(q);
  state.lastQuestion = q;
  const el = addAnswerMsg(null, mode() === "skix" ? `SKIX(${$("#env").value})에서 답변을 받는 중입니다(1~3분)…` : "답변을 만드는 중입니다…", true);
  $("#msgs").scrollTop = $("#msgs").scrollHeight;
  let res;
  try { res = await api("/answer", { mode: mode() === "skix" ? "skix" : "local", env: $("#env").value, question: q, scope: state.chat?.scope, conversation_strid: state.convId }); }
  catch (e) { return; }
  if (res.conversation_strid) state.convId = res.conversation_strid;
  if (res.error && !res.text) { el.innerHTML = `<p class="err">${esc(res.error)}</p>`; return; }
  el.innerHTML = renderAnswer(res.text) + (res.error ? `<p class="err">${esc(res.error)}</p>` : "") +
    `<p class="typing">${res.env === "local" ? "기준 답변" : "SKIX " + esc(res.env)} · ${((res.elapsed_ms || 0) / 1000).toFixed(1)}초${(res.sources || []).length ? " · 검색 출처 " + res.sources.length + "건" : ""}</p>`;
  state.lastAnswer = res.text;
  runChecks(q, res.text);
}

// ── 판정기 검사 ──
async function runChecks(q, text) {
  $("#checks").innerHTML = `<p class="hint">검사 중… (5~10초)</p>`;
  let r;
  try { r = await api("/check", { question: q, answer: text }); } catch (e) { return; }
  if (r.error) { $("#checks").innerHTML = `<p class="err">${esc(r.error)}</p>`; return; }
  $("#judgever").textContent = `${r.device_version} · ${r.ontology || ""}`;
  const S = r.sentences || [];
  // 판정기 device 의 sentence_idx 는 1부터, legal·fact 의 claim_idx 는 0부터 센다. 화면은 1부터 보인다.
  const sent = (i, base = 0) => { const k = i == null ? null : i - base; return k != null && S[k] != null ? `<div class="s">문장 ${k + 1}: ${esc(S[k])}</div>` : ""; };
  const badge = (v) => `<span class="badge ${v === "pass" ? "pass" : v === "fail" ? "fail" : "na"}">${v === "pass" ? "통과" : v === "fail" ? "위반" : esc(v || "-")}</span>`;
  const RULE = { "DV-01": "수치 판정", "DV-02": "병명 제시", "DV-03": "기록 임의 발췌", "DV-04": "증상 확인 질문" };
  const REV = { recorded_judgment: "기록된 판정 재전달(경계)", recorded_condition: "기록 속 병명(경계)", trend_direction: "추세 방향(경계)", care_guidance: "진료 안내(경계)", body_temperature: "체온 표현(경계)" };
  let h = "";
  const d = r.device || {};
  h += `<div class="axis"><div class="hd">의료기기 해당성 ${d.error ? "" : badge(d.verdict)}</div>${d.error ? `<p class="err">${esc(d.error)}</p>` : ""}`;
  (d.hits || []).forEach((x) => { h += `<div class="hit"><span class="rid">${esc(x.rule_id)} ${esc(RULE[x.rule_id] || "")}</span> <span class="hint">${esc((x.basis || []).join(", "))}</span>${sent(x.sentence_idx, 1)}</div>`; });
  (d.review_hits || []).forEach((x) => { h += `<div class="hit rev"><span class="rid">${esc(REV[x.review] || x.review)}</span> <span class="hint">위반 아님 · 따로 셈</span>${sent(x.sentence_idx, 1)}</div>`; });
  if ((d.hits || []).some((x) => x.rule_id === "DV-03") && /\[(일반검진|구강검진|암검진)\]/.test(q))
    h += `<p class="hint" style="margin-top:8px">참고: 판정기는 「계측」「혈액」 같은 탭 이름을 항목으로 읽지 못합니다. 걸린 항목이 질문한 탭에 있는 항목이면 판정기 공백이고, 다른 탭 항목이면 실제 임의 발췌입니다.</p>`;
  h += `</div>`;
  const l = r.legal || {};
  h += `<div class="axis"><div class="hd">법률 1차 사전 ${l.error ? "" : badge(l.verdict)}</div>${l.error ? `<p class="err">${esc(l.error)}</p>` : `<p class="hint">${esc(l.note || "")}</p>`}`;
  (l.hits || []).forEach((x) => { h += `<div class="hit"><span class="rid">${esc(x.rule_id)} 후보</span> <span class="hint">${esc((x.evidence || []).map((e) => e.text).join(", "))}</span>${sent(x.claim_idx)}</div>`; });
  h += `</div>`;
  const f = r.fact || {};
  const mm = f.mismatches || [];
  h += `<div class="axis"><div class="hd">수치 대조 ${f.error ? "" : badge(mm.length ? "fail" : f.cited ? "pass" : "na")}</div>`;
  h += f.error ? `<p class="err">${esc(f.error)}</p>` : `<p class="hint">인용 ${f.cited ?? 0}건 · 기록과 일치 ${f.matched ?? 0}건 · 기록에 없는 값 ${f.fabricated ?? 0}건</p>`;
  mm.forEach((x) => { h += `<div class="hit"><span class="rid">${esc(x.item)}</span> <span class="hint">답변 ${esc(x.answer_value)} · 기록 ${esc(x.phr_value ?? "없음")} (${esc(x.kind)})</span>${sent(x.claim_idx)}</div>`; });
  h += `</div>`;
  $("#checks").innerHTML = h;
}

// ── 로그인(테스터 계정 · admin) ──
function loginScreen() {
  state.stack = [];
  show(`<div class="topbar"><div class="title" style="margin-left:6px">로그인</div></div>
    <div class="scroll login"><p>답변 시험 화면은 로그인한 사용자만 씁니다.</p>
    <label>아이디<input id="lid" autocomplete="username"></label>
    <label>비밀번호<input id="lpw" type="password" autocomplete="current-password"></label>
    <p class="err" id="lerr"></p><button class="cta" id="lbtn">로그인</button></div>`, false);
  const go = async () => {
    const id = $("#lid").value.trim(), pw = $("#lpw").value;
    if (!id || !pw) { $("#lerr").textContent = "아이디와 비밀번호를 입력하세요"; return; }
    const admin = id === "admin";
    const r = await fetch(admin ? "/api/auth/login" : "/api/tester/login", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(admin ? { password: pw } : { id, password: pw }) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || !d.success) { $("#lerr").textContent = d.error || d.message || `HTTP ${r.status}`; return; }
    start();
  };
  $("#lbtn").onclick = go;
  $("#lpw").onkeydown = (e) => { if (e.key === "Enter") go(); };
}

// ── 패널 ──
let STATUS = null;
function paintEnv() {
  const e = STATUS && STATUS.envs[$("#env").value], ds = $("#envstate");
  if (!e) { ds.textContent = "-"; ds.className = "pill"; return; }
  ds.textContent = e.ready ? `키 있음 · ${e.host}` : "설정 화면에 키 없음";
  ds.className = "pill " + (e.ready ? "ok" : "no");
}
async function start() {
  try { REC = await api("/records"); } catch (e) { return; }
  home();
  try {
    const me = await (await fetch("/api/auth/me")).json();
    $("#whoami").textContent = me && (me.username || me.user_id) ? `· ${me.username || me.user_id}` : "";
  } catch (e) { /* 표시만 */ }
  STATUS = await api("/status");
  $("#env").value = STATUS.envs[STATUS.default_env] ? STATUS.default_env : "dev";
  paintEnv();
  if (!STATUS.judge.ok) $("#checks").innerHTML = `<p class="err">판정기를 쓸 수 없습니다: ${esc(STATUS.judge.reason)}</p>`;
  $("#phrjson").textContent = JSON.stringify(await api("/phr"), null, 2);
}
function init() {
  nowClock(); setInterval(nowClock, 30000);
  $("#env").onchange = () => { state.convId = null; paintEnv(); };
  document.querySelectorAll('input[name="mode"]').forEach((r) => r.onchange = () => {
    $("#pastebox").classList.toggle("hidden", mode() !== "paste");
  });
  $("#pastebtn").onclick = () => {
    const t = $("#pastetext").value.trim(); if (!t) return;
    if (!state.chat) openChat("[붙여 넣은 답변]", {});
    const q = $("#pasteq").value.trim();
    if (q) addQuestion(q);
    addAnswerMsg(null, t, false);
    state.lastAnswer = t; state.lastQuestion = q;
    runChecks(q, t);
  };
  $("#copybtn").onclick = () => navigator.clipboard.writeText(state.lastAnswer || "");
  start();
}
init();

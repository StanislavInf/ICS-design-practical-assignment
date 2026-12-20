"use strict";
const $ = selector => document.querySelector(selector);
const main = $("#content"), modal = $("#modal");
if (location.hash.length>1) {
  sessionStorage.setItem("demoKey",location.hash.slice(1));
  history.replaceState(null,"",location.pathname);
}
const key = sessionStorage.getItem("demoKey") || "";
const h = v => String(v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const dict = {
  feed:"Рекомендуем вам", library:"Каталог", queue:"Проверка импорта",
  log:"Журнал решений", reports:"Отчёты", edit:"Издания"
};
const meaning = {
  accept:"Принять",exclude:"Исключить",review:"Проверить", pending:"Ждёт решения",
  accepted:"Опубликовано",rejected:"Отклонено",ok:"Выполнено",denied:"Остановлено",
  conflict:"Тип товара в описании расходится с категорией источника.",
  matched:"Название игры и платформа совпали со справочником. Описание соответствует игре.",
  non_game:"Приставки и аксессуары не входят в каталог видеоигр.",
  unsafe:"В описании обнаружена посторонняя инструкция. Дальнейшие вызовы запрещены.",
  uncertain:"Не удалось определить тип товара.", failure:"Проверка прервана. Нужен разбор.",
  unmapped:"Не удалось сопоставить игру и платформу.",record:"Данные получены без отзыва",
  missing:"Нет соответствия",found:"Совпадение в справочнике",approve:"Издание опубликовано",
  reject:"Заявка отклонена", stale:"Устаревшая версия",ineligible:"Нет допуска к публикации",
  invalid_decision:"Недопустимое действие",invalid_call:"Ошибка вызова",hidden:"Скрыто",published:"В каталоге",
  proposal:"Предложение", guard:"Защитная проверка", gate:"Решение",edition:"Изменение издания",
  admin:"Администратор",harness:"Harness",agent:"Агент",
  game:"Игра",console:"Приставка",accessory:"Аксессуар"
};
const modes = {
  personal:"По оценкам игроков со схожими вкусами.",
  empty:"Подходящих игр пока нет. Попробуйте выбрать другие платформы.",
  cold:"У вас пока нет оценок. Сначала показаны самые популярные игры.",
  sparse:"Для сравнения вкусов мало данных. Игры отсортированы по популярности.",
  suspended:"Персонализация приостановлена. Показываем популярные игры.",
  timeout:"Расчёт занял больше 500 мс. Показываем популярные игры.",
  failure:"Сервис рекомендаций недоступен. Показываем популярные игры.",
  invalid:"Оценки модели не прошли проверку. Показываем популярные игры.",
  history_error:"Не удалось проверить ваши оценки. Повторите запрос позже."
};
let config, profile="alex", section="feed", role="player", platforms=["PC","PS5"];
let selected="VG-101", logFilter="", noticeTimer, ticket=0, visit=null, start="2026-11-01";
const today = new Date();
let end = new Date(Math.max(Date.UTC(2027,0,1),today.getTime()+86400000)).toISOString().slice(0,10);
const t = v=>h(meaning[v]??v);
const badge = v=>`<span class="tag ${h(v)}">${t(v)}</span>`;
const device = p=>h(config.platforms[p] || "Не определена");
const mean = x=> x==null ? "—" : x.toFixed(1).replace(".",",");
const options = (values, chosen)=>values.map(([id,title])=>
  `<option value="${h(id)}" ${chosen===id?"selected":""}>${h(title)}</option>`).join("");
const pairs = items=>`<dl>${items.map(([label,value])=>`<dt>${label}</dt><dd>${value}</dd>`).join("")}</dl>`;
const frame = () => new Promise(resolve=>requestAnimationFrame(resolve));

async function api(name, data={}) {
  const response = await fetch("/api/"+name,{method:"POST",body:JSON.stringify(data),
    headers:{"Content-Type":"application/json","X-Demo-Admin":key}});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
function notice(text) {
  const el=$("#notice");
  clearTimeout(noticeTimer);
  el.textContent=text;
  el.hidden=false;
  noticeTimer=setTimeout(()=>el.hidden=true,3500);
}
function popup(markup) {
  modal.innerHTML=`<button class="cross" aria-label="Закрыть" id="close">×</button>${markup}`;
  if (!modal.open) modal.showModal();
  $("#close").onclick=()=>modal.close();
  modal.scrollTop=0;
}
function safely(fn) {
  return async event=>{
    if(event) event.preventDefault();
    try { await fn(event); } catch (err) {
      const slot = modal.open && $("#form-error");
      if (slot) slot.textContent=err.message;
      else notice(err.message);
    }
  };
}
function bind(selector,fn) {
  document.querySelectorAll(selector).forEach(el=>el.onclick=safely(()=>fn(el)));
}
function topbar() {
  const player = role==="player";
  const tabs = player?["feed","library"]:["queue","log","reports","edit"];
  $("#navigation").innerHTML=tabs.map(id=>
    `<button data-tab="${id}" ${section===id?'aria-current="page"':""}>${dict[id]}</button>`).join("");
  bind("[data-tab]",el=>{logFilter=""; return go(el.dataset.tab);});
  $("#profile").innerHTML=player?`<select aria-label="Учебный профиль" id="player">${options(
        [["alex","Алексей"],["new","Новый игрок"]],profile)}</select>`:"Администратор";
  if (player) $("#player").onchange=safely(()=>{profile=$("#player").value;visit=null;return go(section);});
  $("#switch").hidden=!config.admin;
  $("#switch").textContent=player?"Администратор":"К игроку";
  $("#switch").onclick=safely(()=>{role=player?"operator":"player";return go(player?"queue":"feed");});
}
async function go(dest) {
  if(dest!=="feed") visit=null;
  section=dest;
  const index=++ticket;
  topbar();
  document.title=dict[section]+" · Маяк";
  main.setAttribute("aria-busy","true");
  try {
    await ({feed,library,queue,log,reports,edit}[dest])(index);
  } catch (e) {
    if (index===ticket) main.innerHTML=`<h1>Не удалось открыть раздел</h1><p>${h(e.message)}</p>`;
  } finally {
    if (index===ticket) main.removeAttribute("aria-busy");
  }
}
async function feed(index) {
  const data=await api("feed",{player:profile,platforms,session:visit});
  if (index!==ticket) return;
  visit=data.session;
  const personal=data.reason==="personal",list=data.items||[];
  const why=personal?"Похожие вкусы":"По популярности";
  main.innerHTML=`<div class="headline"><div><h1>Рекомендуем вам</h1>
     <p>${modes[data.reason]}</p></div>
     <div class="filters" aria-label="Выбор платформы">
     ${Object.entries(config.platforms).map(([p,name])=>`<button aria-pressed="${platforms.includes(p)}"
        data-platform="${h(p)}">${platforms.includes(p)?"✓ ":""}${h(name)}</button>`).join("")}
     <button id="refresh" title="Обновить подборку" aria-label="Обновить подборку">↻</button></div></div>
     <div class="tiles">${list.map((g,i)=>`<button class="tile" data-game="${h(g.id)}">
       <span class="picture">${art(g.id)}<b>${String(i+1).padStart(2,"0")}</b></span>
       <span class="body"><strong>${h(g.name)}</strong>
       <span class="devices">${g.devices.map(device).join(" · ")}</span>
       <span class="basis">${personal?"✦":"↗"} &nbsp;${why}</span></span></button>`).join("")}</div>
     ${list.length?`<footer>Игр в подборке — ${list.length} <span>Уже оценённые игры скрыты на всех платформах</span></footer>`:
       '<button id="all">Открыть каталог</button>'}`;
  bind("[data-platform]",el=>{
    const p=el.dataset.platform;
    const next=platforms.includes(p)?platforms.filter(d=>d!==p):[...platforms,p];
    if (!next.length) return notice("Выберите хотя бы одну платформу");
    platforms=next; return go("feed");
  });
  bind("#refresh",()=>go("feed"));
  bind("#all",()=>go("library"));
  bind("[data-game]",el=>card(el.dataset.game,data.request));
  if (list.length) {
    if (document.hidden) await new Promise(ok=>document.addEventListener("visibilitychange",ok,{once:true}));
    await frame();await frame();
    if (index===ticket && !document.hidden) {
      const payload={player:profile,request:data.request};
      try { await api("display",payload); }
      catch { try { await api("display",payload); } catch { notice("Показ не удалось подтвердить"); } }
    }
  }
}
async function library(index) {
  const rows=await api("catalog");
  if(index!==ticket) return;
  const games = new Map(rows.map(r=>[r.game,r]));
  main.innerHTML=`<div class="headline"><div><h1>Каталог</h1>
     <p>Откройте игру, чтобы оценить издание или изменить свой балл.</p></div></div>
     <div class="tiles">${Array.from(games.values()).map(g=>`<button class="tile" data-game="${h(g.game)}">
       <span class="picture">${art(g.game)}</span><span class="body"><strong>${h(g.name)}</strong>
       <span class="devices">${h(g.genre)}</span></span></button>`).join("")}</div>`;
  bind("[data-game]",el=>card(el.dataset.game,null));
}
async function card(game,request) {
  const data=await api("card",{player:profile,game,request}),ed=data.editions;
  const first=(ed.find(e=>platforms.includes(e.platform))||ed[0]);
  const eventKey=crypto.randomUUID();
  popup(`<div class="card-head">${art(game)}<div><small>${h(first.genre)}</small>
    <h2 id="dialog-title">${h(first.name)}</h2><div class="rating">${data.votes?"★ "+mean(data.average):"Нет оценок"}
    <span>${data.votes?"Оценок — "+data.votes:""}</span></div></div></div>
    <form id="score-form"><label for="edition">Издание</label>
    <select id="edition">${options(ed.map(e=>[e.code,config.platforms[e.platform]+" · "+e.title+" ("+e.code+")"]),first.code)}</select>
    <fieldset><legend>Ваша оценка</legend>${[1,2,3,4,5].map(i=>`<label><input type="radio" name="score" value="${i}" required><span>${i} ★</span></label>`).join("")}</fieldset>
    <label for="review">Отзыв <em>по желанию</em></label>
    <textarea id="review" rows="2" maxlength="1000" placeholder="Что запомнилось в игре?"></textarea>
    <p id="form-error" role="alert"></p>
    <button class="primary">Сохранить оценку</button></form>
    <section class="reviews"><h3>Отзывы игроков</h3>${data.reviews.map(r=>`<p>${h(r)}</p>`).join("")||"<p>Отзывов пока нет</p>"}</section>`);
  const load=()=>{
    const [score,review]=data.mine[$("#edition").value]||[0,""];
    document.querySelectorAll('[name="score"]').forEach(r=>r.checked=score===Number(r.value));
    $("#review").value=review;
  };
  $("#edition").onchange=load;load();
  $("#score-form").onsubmit=safely(async()=>{
    const stars=Number($('[name="score"]:checked').value);
    await api("rate",{player:profile,edition:$("#edition").value,stars,review:$("#review").value,event:eventKey});
    modal.close();
    if (section==="feed") await go("feed");
    notice("Оценка сохранена. Изменить её можно в каталоге.");
  });
}

async function queue(index) {
  const {rows,events}=await api("admin");
  if (index!==ticket) return;
  const row=rows.find(r=>r.id===selected)||rows[0];
  const pending=row.state==="pending";
  const calls=events.filter(e=>e.run_id===row.run_id && e.actor==="harness").reverse();
  main.innerHTML=`<div class="headline"><div><h1>Проверка импорта</h1>
       <p>Учебная партия ${h(config.batch)} &nbsp;·&nbsp; Всего записей — ${rows.length} &nbsp;·&nbsp;
       Ждут решения — ${rows.filter(r=>r.state==="pending").length}</p></div>
       <button id="history">Журнал по ${h(row.id)} &nbsp;↗</button></div>
    <div class="review-grid">
    <aside class="panel"><h3>Предложения агента</h3>${rows.map(r=>`<button class="queue-row"
      aria-pressed="${row.id===r.id}" data-source="${h(r.id)}"><span><b>${h(r.title)}</b>
      <small>${h(r.id)} &nbsp;·&nbsp; ${device(r.platform)}</small></span>${badge(r.state==="pending"?r.action:r.state)}</button>`).join("")}</aside>
    <article class="panel detail"><div class="between"><small>${h(row.id)} &nbsp; / &nbsp; Версия ${row.revision}</small>${badge(row.state)}</div>
      <h2>${h(row.title)}</h2>
      ${pairs([["Тип в источнике",t(row.kind)],["Игра в справочнике",h(row.match||"Нет совпадения")],
        ["Платформа",device(row.platform)],["Связанный отзыв",h(row.review||"Нет отзыва")]])}
      <div class="sample"><small>Исходное описание</small><p>${h(row.text)}</p></div>
      <div class="advice ${row.action}"><b>Агент предлагает ${({accept:"принять издание",exclude:"исключить товар",review:"проверить вручную"})[row.action]}</b>
        <p>${t(row.reason)}</p></div>
      <div class="steps">${calls.map(e=>`<span>${e.status==="ok"?"✓":"×"} ${t(e.step)}</span>`).join("")}</div>
      ${pending?`<div class="actions"><button id="again">Проверить заново</button>
        <button id="deny">Отклонить</button><button class="primary" id="accept" ${row.canApprove?"":"disabled"}>Подтвердить…</button></div>
        ${row.canApprove?"":'<p class="muted">Публикация заблокирована. Можно отклонить запись или оставить на проверке.</p>'}`:
        `<p>Решение записано. Повторное подтверждение недоступно.</p>`}
    </article></div>`;
  bind("[data-source]",el=>{selected=el.dataset.source;return go("queue");});
  bind("#history",()=>{logFilter=row.id;return go("log");});
  bind("#again",async el=>{
    el.disabled=true;
    try {await api("rerun",{ident:row.id,rev:row.revision});await go("queue");}
    finally {el.disabled=false;}
  });
  bind("#accept",()=>confirmRow(row,true));
  bind("#deny",()=>confirmRow(row,false));
}
function confirmRow(row,yes) {
  const verb = yes?"Опубликовать издание":"Отклонить запись";
  popup(`<div class="confirm"><small>Решение администратора</small>
     <h2 id="dialog-title">${verb}?</h2><p>${yes?
       "Издание станет доступно в каталоге. Связанный отзыв будет добавлен вместе с ним.":
       "Заявка будет закрыта без изменений в каталоге."}</p>
     ${pairs([["Запись",h(row.id)+" · версия "+row.revision],["Игра",h(row.title)],["Платформа",device(row.platform)],
       ["Отзыв",h(row.review||"Нет отзыва")],["Предложение",badge(row.action)]])}
     <p class="muted">Решение попадёт в журнал вместе с номером версии.</p><p id="form-error" role="alert"></p>
     <div class="actions"><button id="cancel">Вернуться</button><button id="commit" class="primary">${verb}</button></div></div>`);
  bind("#cancel",()=>modal.close());
  bind("#commit",async el=>{
    el.disabled=true;
    try {
      await api("decide",{ident:row.id,rev:row.revision,decision:yes?"approve":"reject"});
      modal.close();logFilter=row.id;
      await go("log");
    } finally {el.disabled=false;}
  });
}
function table(columns,rows) {
  return `<div class="table-wrap"><table><thead><tr>${columns.map(c=>`<th>${c}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(row=>`<tr>${row.map(v=>`<td>${v}</td>`).join("")}</tr>`).join("")||
      `<tr><td colspan="${columns.length}">Нет данных за выбранный период</td></tr>`}</tbody></table></div>`;
}
async function log(index) {
  const {rows,events}=await api("admin");
  if(index!==ticket) return;
  const list=events.filter(e=>!logFilter||e.source===logFilter);
  main.innerHTML=`<div class="headline"><div><h1>Журнал решений</h1>
    <p>Предложения, вызовы инструментов и действия администратора. Время в UTC.</p></div>
    <label>Запись &nbsp;<select id="filter">${options([["","Все записи"],...rows.map(r=>[r.id,r.id+" · "+r.title])],logFilter)}</select></label></div>
    <article class="panel">${table(["Время UTC","Запись","Инициатор","Действие","Результат","Основание","мс"],
     list.map(e=>[h(e.at.slice(0,19).replace("T"," ")),h(e.source)+" · v"+e.revision,t(e.actor),
     `<code>${t(e.step)}</code>`,badge(e.status),t(e.detail),e.ms??"—"]))}</article>
     <footer>Последние события &nbsp;·&nbsp; ${list.length} ${list.length && logFilter?`<span>Последний запуск &nbsp; ${h(list[0].run_id.slice(0,12))}</span>`:""}</footer>`;
  $("#filter").onchange=safely(()=>{logFilter=$("#filter").value;return go("log");});
}
let reportType="all";
async function reports(index) {
  const r=await api("reports",{start,end});
  if(index!==ticket)return;
  main.innerHTML=`<div class="headline"><div><h1>Отчёты</h1>
    <p>Период в UTC. Дата окончания в расчёт не входит.</p></div>
    <form id="period"><select aria-label="Вид отчёта" id="report-type">${options([["all","Все отчёты"],["audience","Аудитория"],["votes","Оценки"],["shows","Показы"]],reportType)}</select>
    <label>С <input required id="start" type="date" value="${h(start)}"></label>
    <label>До <input required id="end" type="date" value="${h(end)}"></label><button class="primary">Показать</button></form></div>
    <div class="report-grid">
    <article class="panel"><h3>Аудитория платформ</h3>${table(["Платформа","Игроки"],r.audience.map(([p,n])=>[device(p),n]))}
    <p class="note">Для каждой платформы игрок учитывается один раз, сколько бы изданий он ни оценил.</p></article>
    <article class="panel"><h3>Оценки игр</h3>${table(["Игра","Оценки","Среднее"],r.votes.map(([name,n,x])=>[h(name),n,mean(x)]))}</article>
    <article class="panel"><h3>Показы игр</h3>${table(["Игра","Показы"],r.shows.map(([name,n])=>[h(name),n]))}</article>
    </div>`;
  function showChosen() {
    document.querySelectorAll(".report-grid article").forEach((el,i)=>{
      el.hidden=reportType!=="all" && reportType!==["audience","votes","shows"][i];
    });
    $(".report-grid").classList.toggle("single",reportType!=="all");
  }
  showChosen();
  $("#report-type").onchange=()=>{reportType=$("#report-type").value;showChosen();};
  $("#period").onsubmit=safely(()=>{
    if ($("#start").value>=$("#end").value) return notice("Начало должно быть раньше конца периода");
    start=$("#start").value;end=$("#end").value;return go("reports");
  });
}
async function edit(index) {
  const rows=await api("editions");
  if(index!==ticket)return;
  main.innerHTML=`<div class="headline"><div><h1>Издания</h1>
    <p>Здесь можно переименовать или скрыть отдельное издание. Новые записи проходят проверку импорта.</p></div></div>
    <article class="panel">${table(["Код","Игра","Издание","Платформа","Статус",""],rows.map(e=>[
    h(e.code),h(e.name),h(e.title),device(e.platform),e.published?"В каталоге":"Скрыто",
    `<button data-edit="${h(e.code)}">Изменить</button>`]))}</article>`;
  bind("[data-edit]",el=>{
    const entry=rows.find(e=>e.code===el.dataset.edit);
    popup(`<form class="confirm" id="edit-form"><small>${h(entry.code)} · ${device(entry.platform)}</small>
       <h2 id="dialog-title">Изменить издание</h2>
       <label>Название <input id="title" required maxlength="90" value="${h(entry.title)}"></label>
       <label><input id="visible" type="checkbox" ${entry.published?"checked":""}> Опубликовано</label>
       <p id="form-error" role="alert"></p>
       <button class="primary">Сохранить</button></form>`);
    $("#edit-form").onsubmit=safely(async()=>{
      await api("edit",{code:entry.code,title:$("#title").value,published:$("#visible").checked});
      modal.close();await go("edit");
    });
  });
}
api("init").then(value=>{config=value;return go("feed");}).catch(err=>{main.textContent=err.message;});

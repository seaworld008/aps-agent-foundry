"use strict";

const byId = (name) => document.getElementById(name);
const palette = ["#087a69","#a65424","#436e99","#756192","#648044","#995772"];
let snapshot, baseline, alternative, current, busy = false, tab = "orders";

function node(tag, content = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = content;
  if (cls) el.className = cls;
  return el;
}

function notify(message, error = false) {
  byId("notice").textContent = message;
  byId("notice").classList.toggle("error", error);
}

async function request(url, init) {
  const response = await fetch(url, init);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "本地请求失败。");
  return data;
}

function postJson(url, data) {
  return request(url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)});
}

async function action(label, callback) {
  if (busy) return;
  busy = true;
  const controls = [...document.querySelectorAll("#scenario input,#scenario select,#scenario textarea,#scenario button,#choose")];
  controls.forEach(el => el.disabled = true);
  notify(label);
  try {
    await callback();
  } catch (error) {
    notify(error.message + (usable(current) ? "\n仍显示上一份通过复核的草案。" : ""), true);
  } finally {
    controls.forEach(el => el.disabled = false);
    busy = false;
    byId("solve").disabled = byId("translate").disabled = byId("add-window").disabled = !snapshot;
  }
}

function usable(plan) {
  return Boolean(plan && plan.validation.passed && plan.tasks.length &&
    ["OPTIMAL", "FEASIBLE"].includes(plan.solver_status));
}

function failure(plan) {
  return [plan.solver_status, plan.message, ...plan.validation.violations,
    ...plan.blocked.map(b => b.order_id + " · " + b.reason)].filter(Boolean).join("\n");
}

function selectedScenario() {
  return {
    urgent_order_ids: [...document.querySelectorAll("#urgents input:checked")].map(el => el.value),
    downtime: [...document.querySelectorAll(".window")].map(el => {
      const machine_id = el.querySelector("select").value;
      const [start, end] = el.querySelectorAll("input");
      if (!Number.isInteger(start.valueAsNumber) || !Number.isInteger(end.valueAsNumber) ||
          start.valueAsNumber < 0 || end.valueAsNumber <= start.valueAsNumber) {
        throw new Error("停机窗口的开始和结束须为非负整数分钟，结束必须晚于开始。");
      }
      return {machine_id, start_min:start.valueAsNumber, end_min:end.valueAsNumber};
    })
  };
}

function machineIds() {
  return [...new Set(snapshot.shifts.map(w => w.machine_id))].sort();
}

function addWindow(data = {}) {
  const row = node("div", "", "window");
  const select = node("select");
  machineIds().forEach(id => select.append(new Option(id, id)));
  if (data.machine_id) select.value = data.machine_id;
  const machineLabel = node("label", "机台");
  machineLabel.append(select);
  row.append(machineLabel);
  for (const [label, name] of [["开始/min","start_min"], ["结束/min","end_min"]]) {
    const wrapper = node("label", label);
    const input = node("input");
    input.type = "number"; input.min = "0"; input.step = "1"; input.required = true;
    input.value = data[name] ?? "";
    wrapper.append(input); row.append(wrapper);
  }
  const remove = node("button", "×", "text-btn");
  remove.type = "button"; remove.setAttribute("aria-label", "删除停机窗口");
  remove.addEventListener("click", () => { row.remove(); pendingConditions(); });
  row.append(remove); byId("windows").append(row);
}

function replaceConditions(scenario) {
  byId("urgents").replaceChildren();
  for (const order of snapshot.orders) {
    const label = node("label");
    const box = node("input");
    box.type = "checkbox"; box.value = order.order_id;
    box.checked = scenario.urgent_order_ids.includes(order.order_id);
    label.append(box, document.createTextNode(order.order_id));
    byId("urgents").append(label);
  }
  byId("windows").replaceChildren();
  scenario.downtime.forEach(addWindow);
}

async function activate(input, name) {
  const plan = await postJson("/api/solve", {snapshot:input, scenario:{}});
  if (!usable(plan) && usable(current)) throw new Error("新快照的基线未通过。\n" + failure(plan));
  snapshot = input; baseline = plan; alternative = null;
  byId("snapshot-label").textContent = name + "  ·  " + input.snapshot_id + "  ·  零点 " + input.origin;
  replaceConditions({urgent_order_ids:[], downtime:[]});
  draw(plan);
  notify(usable(plan) ? "已生成基线。可以调整优先工单或设备停机窗口。" : failure(plan), !usable(plan));
}

function orderColor(id) {
  return palette[snapshot.orders.findIndex(o => o.order_id === id) % palette.length] || "#536660";
}

function readTime(minute) {
  if (minute == null) return "—";
  // Render the snapshot's wall-clock time regardless of the browser's own timezone.
  const localZero = snapshot.origin.replace(/(?:Z|[+-]\d\d:\d\d)$/,"") + "Z";
  const value = new Date(Date.parse(localZero) + minute * 60_000);
  return Number.isNaN(value.valueOf()) ? minute + " min" : value.toISOString().slice(5,16).replace("T", " ");
}

function draw(plan) {
  current = plan;
  byId("count").textContent = usable(plan) ? plan.orders.length : "—";
  byId("finish").textContent = usable(plan) ? readTime(Math.max(...plan.orders.map(o => o.finish_min))) : "—";
  byId("late").textContent = usable(plan) ? plan.orders.filter(o => o.delay_min > 0).length : "—";
  byId("blocked-count").textContent = new Set(plan.blocked.map(b => b.order_id)).size;
  byId("show-base").disabled = !baseline;
  byId("show-alt").disabled = !alternative;
  byId("show-base").setAttribute("aria-pressed", String(plan === baseline));
  byId("show-alt").setAttribute("aria-pressed", String(plan === alternative));
  const label = plan === baseline ? "基线草案" : "重排草案";
  byId("version").textContent = [label,plan.plan_version,plan.solver_status,usable(plan) ? "独立复核通过" : "无可执行排程"].join(" · ");
  byId("task-detail").textContent = "";
  renderChart(); renderImpact(); renderTable();
}

function colorKey(label, color, cssClass = "") {
  const key = node("span", "", "key");
  const swatch = node("i", "", "swatch " + cssClass);
  swatch.style.backgroundColor = color;
  key.append(swatch, document.createTextNode(label));
  byId("legend").append(key);
}

function renderChart() {
  const timeline = byId("timeline");
  timeline.replaceChildren(); byId("legend").replaceChildren();
  if (!usable(current)) {
    timeline.append(node("p", "本版无可执行工序，请检查阻塞和校验信息。", "muted"));
    return;
  }
  current.orders.forEach(o => colorKey(o.order_id, orderColor(o.order_id)));
  if (current.scenario.downtime.length) colorKey("检修窗口", "", "maintenance");
  const end = Math.max(1, ...current.tasks.map(t => t.end_min), ...current.scenario.downtime.map(w => w.end_min));
  const axisRow = node("div", "", "track-row");
  const axis = node("div", "", "axis");
  for (let i = 0; i <= 5; i++) {
    const tick = node("span", String(Math.round(end * i / 5)));
    tick.style.left = (20 * i) + "%"; axis.append(tick);
  }
  axisRow.append(node("small", "机台 / 分钟"), axis); timeline.append(axisRow);
  for (const machine of machineIds()) {
    const row = node("div", "", "track-row");
    const lane = node("div", "", "lane");
    const addBar = (start, finish, short, detail, color, isMaintenance = false) => {
      const bar = node("button", short, isMaintenance ? "bar maintenance" : "bar");
      bar.style.left = (start / end * 100) + "%";
      bar.style.width = ((finish - start) / end * 100) + "%";
      if (color) bar.style.backgroundColor = color;
      bar.title = detail; bar.setAttribute("aria-label", detail);
      bar.addEventListener("click", () => { byId("task-detail").textContent = detail; });
      lane.append(bar);
    };
    for (const w of current.scenario.downtime.filter(w => w.machine_id === machine)) {
      addBar(w.start_min,w.end_min,"检修",machine+" · 检修 "+w.start_min+"–"+w.end_min+" min","", true);
    }
    for (const t of current.tasks.filter(t => t.machine_id === machine)) {
      const detail = [t.order_id, "第 "+t.reel_no+" 盘",t.process_name,machine,
        "准备 "+(t.run_start_min-t.start_min)+" min",
        readTime(t.start_min)+" → "+readTime(t.end_min)].join(" · ");
      const short = t.order_id.split("-").pop() + "/" + t.reel_no;
      addBar(t.start_min,t.end_min,short,detail,orderColor(t.order_id));
      lane.lastChild.dataset.order = t.order_id;
      lane.lastChild.dataset.reel = t.reel_no;
      lane.lastChild.dataset.step = t.step_seq;
    }
    row.append(node("span", machine, "machine"), lane); timeline.append(row);
  }
}

function renderImpact() {
  const area = byId("impact");
  area.hidden = current !== alternative || !usable(current) || !usable(baseline);
  if (area.hidden) return;
  const key = t => JSON.stringify([t.order_id,t.reel_no,t.step_seq]);
  const previous = new Map(baseline.tasks.map(t => [key(t),t]));
  const moved = current.tasks.filter(t => {
    const orig = previous.get(key(t));
    return orig && (orig.machine_id !== t.machine_id || orig.start_min !== t.start_min ||
      orig.end_min !== t.end_min || orig.run_start_min !== t.run_start_min);
  });
  const totalDelay = p => p.orders.reduce((sum, o) => sum + o.delay_min, 0);
  byId("impact-text").textContent = "两版均有排程的盘工序中，" +
    new Set(moved.map(t => t.order_id)).size + " 张工单共 " + moved.length +
    " 道盘工序发生变化。各版已排工单合计延期由 " + totalDelay(baseline) +
    " 分钟变为 " + totalDelay(current) + " 分钟。";
  const evidence = byId("evidence");
  evidence.replaceChildren();
  const firstPerOrder = new Map();
  for (const task of moved) {
    if (!firstPerOrder.has(task.order_id)) firstPerOrder.set(task.order_id, task);
  }
  for (const task of firstPerOrder.values()) {
    const orig = previous.get(key(task));
    const text = task.order_id + " · 盘 " + task.reel_no + " / " + task.process_name +
      "：" + orig.machine_id + " " + readTime(orig.start_min) + "–" + readTime(orig.end_min) +
      " → " + task.machine_id + " " + readTime(task.start_min) + "–" + readTime(task.end_min);
    const button = node("button", text, "evidence-link");
    button.addEventListener("click", () => {
      const bar = [...document.querySelectorAll(".bar[data-order]")].find(el =>
        el.dataset.order === task.order_id && Number(el.dataset.reel) === task.reel_no &&
        Number(el.dataset.step) === task.step_seq);
      if (bar) { bar.focus(); bar.click(); }
    });
    evidence.append(button);
  }
}

function tableData() {
  if (tab === "orders") {
    const reference = new Map((baseline?.orders || []).map(o => [o.order_id, o]));
    const active = new Map(current.orders.map(o => [o.order_id, o]));
    return {headers:["工单","规格","承诺交期","基线完工","本版完工","延期/min","延期变化/min","状态"],
      rows:snapshot.orders.map(o => {
        const ref=reference.get(o.order_id), now=active.get(o.order_id);
        const change=ref && now ? now.delay_min-ref.delay_min : null;
        return [o.order_id,o.product_code,readTime(o.due_min),readTime(ref?.finish_min),
          readTime(now?.finish_min),now?.delay_min ?? "—",change == null ? "—" : (change>0 ? "+" : "")+change,
          now ? (now.delay_min ? "延期" : "按期") : (current.blocked.some(b => b.order_id===o.order_id) ? "阻塞" : "未排")];
      }), caption:"延期变化以同一快照的基线为参照，正数表示延期增加。"};
  }
  if (tab === "tasks") {
    return {headers:["工单","规格","盘号","盘长/m","工序","工序名称","机台","准备开始/min","加工开始/min","完工/min"],
      rows:current.tasks.map(t => [t.order_id,t.product_code,t.reel_no,t.length_m,t.step_seq,t.process_name,t.machine_id,t.start_min,t.run_start_min,t.end_min]),
      caption:"每行代表一个交付盘的一道工序。准备时间与加工时间均占用机台。"};
  }
  if (tab === "blocks") {
    return {headers:["工单","原因","物料","缺口数量","单位"],
      rows:current.blocked.map(b => [b.order_id,b.reason,b.material_code || "—",b.material_code ? b.shortage_qty : "—", snapshot.bom.find(r => r.material_code === b.material_code)?.unit || "—"]),
      caption:"补齐缺料或资料后，重新导入快照并排产。"};
  }
  return {headers:["物料","单位","现货","确认在途","到料时点/min"],
    rows:snapshot.inventory.map(s => [s.material_code,s.unit,s.on_hand,s.incoming_qty,s.arrival_min]),
    caption:"库存与确认到料来自当前快照。"};
}

function renderTable() {
  const table = byId("grid");
  table.replaceChildren();
  const {headers,rows,caption} = tableData();
  const head = table.createTHead().insertRow();
  headers.forEach(value => head.append(node("th", value)));
  const body = table.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    values.forEach(value => { row.insertCell().textContent = value ?? "—"; });
  }
  if (!rows.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan=headers.length; cell.textContent=tab === "blocks" ? "本版没有阻塞工单。" : "暂无记录。";
  }
  byId("table-caption").textContent = caption;
  byId("download").disabled = !rows.length || (["tasks","orders"].includes(tab) && !usable(current));
}

function downloadTable() {
  if (byId("download").disabled) return;
  const {headers,rows} = tableData();
  const fields=["快照","方案版本","排程零点","优先工单","停机条件/min",...headers];
  const urgent=current.scenario.urgent_order_ids.join(" / ");
  const windows=current.scenario.downtime.map(w => w.machine_id+" ["+w.start_min+","+w.end_min+")").join(" / ");
  const all=[fields,...rows.map(r => [snapshot.snapshot_id,current.plan_version,snapshot.origin,urgent,windows,...r])];
  const quote = value => {
    let text = String(value ?? "");
    if (typeof value === "string" && /^[\s]*[=+@-]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"','""') + '"';
  };
  const blob = new Blob(["\uFEFF",all.map(r => r.map(quote).join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"});
  const url=URL.createObjectURL(blob), link=node("a");
  link.href=url; link.download="cable-"+tab+"-"+current.plan_version+".csv"; link.click();
  setTimeout(() => URL.revokeObjectURL(url),2000);
}

byId("choose").onclick = () => byId("file").click();
byId("file").onchange = () => {
  const file=byId("file").files[0]; byId("file").value="";
  if (!file) return;
  action("正在读取文件并生成基线…", async () => {
    const fmt=file.name.split(".").pop().toLowerCase();
    if (!["xlsx","zip"].includes(fmt)) throw new Error("请选择 .xlsx 或 .zip 模板文件。");
    const input=await request("/api/import?format="+fmt,{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:file});
    await activate(input,file.name);
  });
};
const pendingConditions = () => notify("表单条件待计算。当前图表和导出仍对应已显示的方案版本。");
byId("scenario").addEventListener("input", event => {
  if (event.target.closest("#urgents,.window")) pendingConditions();
});
byId("add-window").onclick=() => { addWindow(); pendingConditions(); };
byId("scenario").onsubmit=event => {
  event.preventDefault();
  action("正在计算并独立校验…", async () => {
    const scenario=selectedScenario();
    const plan=await postJson("/api/solve",{snapshot,scenario});
    if (!usable(plan)) throw new Error(failure(plan));
    alternative=plan; draw(plan); notify("重排草案已通过复核。可在基线与重排之间切换。");
  });
};
byId("translate").onclick=() => action("正在提取工单及检修窗口…", async () => {
  if (!byId("consent").checked) throw new Error("请先确认本次指令的发送范围。");
  const scenario=await postJson("/api/translate",{snapshot,note:byId("note").value,consent:true});
  replaceConditions(scenario);
  notify("已提取条件。请核对工单、机台和时间，再点击重排。");
});
byId("show-base").onclick=() => draw(baseline);
byId("show-alt").onclick=() => draw(alternative);
byId("download").onclick=downloadTable;
document.querySelectorAll(".tab").forEach(button => button.onclick=() => {
  tab=button.dataset.tab;
  document.querySelectorAll(".tab").forEach(el=>el.setAttribute("aria-pressed",String(el===button)));
  if(current) renderTable();
});
action("正在生成默认快照的基线草案…", async () => activate(await request("/api/default"),"启动快照"));

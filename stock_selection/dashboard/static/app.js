const state = { dates: [], snapshot: null, pollTimer: null };

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || response.statusText);
  }
  return response.json();
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.tab === name);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${name}`);
  });
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
});

async function refreshScheduler() {
  try {
    const status = await fetchJSON("/api/scheduler");
    const done = status.today_done ? "✓已跑" : "未跑";
    const next = status.next_run || "—";
    document.getElementById("scheduler-status").textContent =
      `下次运行 ${next} ┃ 今日 ${done}`;
  } catch (err) {
    document.getElementById("scheduler-status").textContent = "调度状态不可用";
  }
}

async function loadDates() {
  const data = await fetchJSON("/api/dates");
  state.dates = data.dates;
  const container = document.getElementById("date-list");
  if (!state.dates.length) {
    container.innerHTML = '<div class="empty-state">还没有数据，等待今晚自动运行，或在「运行任务」里手动补跑。</div>';
    return;
  }
  container.innerHTML = "";
  state.dates.forEach((entry, index) => {
    const div = document.createElement("div");
    div.className = "date-item" + (index === 0 ? " active" : "");
    div.innerHTML = `<span>${entry.date}</span><span>${entry.candidate_count}</span>`;
    div.addEventListener("click", () => {
      document.querySelectorAll(".date-item").forEach((d) => d.classList.remove("active"));
      div.classList.add("active");
      loadSnapshot(entry.date);
    });
    container.appendChild(div);
  });
  loadSnapshot(state.dates[0].date);
}

async function loadSnapshot(date) {
  const snapshot = await fetchJSON(`/api/snapshot?date=${date}`);
  state.snapshot = snapshot;
  renderSummary(snapshot.summary);
  renderTable(snapshot.candidates);
  document.getElementById("detail-drawer").classList.add("hidden");
}

function renderSummary(summary) {
  const states = summary.entry_state_distribution || {};
  const max = Math.max(1, ...Object.values(states));
  const bars = Object.entries(states)
    .map(([label, value]) => {
      const width = Math.round((value / max) * 120);
      return `<div>${label} <span class="bar" style="display:inline-block;width:${width}px"></span> ${value}</div>`;
    })
    .join("");
  document.getElementById("summary").innerHTML = `
    <div class="card">候选 ${summary.candidate_count}</div>
    <div class="card">均分 ${summary.avg_composite_score}</div>
    <div class="card">板块 ${Object.keys(summary.sector_distribution || {}).length}</div>
    <div class="card">${bars}</div>`;
}

function renderTable(candidates) {
  const rows = candidates
    .map(
      (c, i) => `<tr class="candidate-row" data-index="${i}">
        <td>${c.rank}</td><td>${c.symbol}</td><td>${c.name}</td>
        <td>${c.sector}</td><td>${c.composite_score}</td>
        <td>${c.trend_score}</td><td>${c.leader_type}</td>
        <td>${c.sentiment_score}</td><td>${c.shape_risk_score}</td>
        <td>${c.entry_state}</td></tr>`
    )
    .join("");
  document.getElementById("candidate-table").innerHTML = `
    <table><thead><tr>
      <th>排名</th><th>代码</th><th>名称</th><th>板块</th><th>综合</th>
      <th>趋势</th><th>龙头</th><th>情绪</th><th>风险</th><th>状态</th>
    </tr></thead><tbody>${rows}</tbody></table>`;
  document.querySelectorAll(".candidate-row").forEach((row) => {
    row.addEventListener("click", () => showDetail(Number(row.dataset.index)));
  });
}

function showDetail(index) {
  const c = state.snapshot.candidates[index];
  const list = (items) => (items || []).map((x) => `<li>${x}</li>`).join("");
  const drawer = document.getElementById("detail-drawer");
  drawer.classList.remove("hidden");
  drawer.innerHTML = `
    <h3>${c.symbol} ${c.name} — ${c.entry_state}</h3>
    <p><b>入场判断</b></p><ul>${list(c.entry_reasons)}</ul>
    <p><b>理由</b></p><ul>${list(c.reasons)}</ul>
    <p><b>风险提示</b></p><ul>${list(c.risk_notes)}</ul>
    <p><b>观察计划</b></p><ul>${list(c.watch_plan && c.watch_plan.observation_conditions)}</ul>
    <p><b>风险线</b></p><ul>${list(c.watch_plan && c.watch_plan.risk_lines)}</ul>
    <p><b>失效条件</b></p><ul>${list(c.watch_plan && c.watch_plan.invalidation_conditions)}</ul>`;
}

async function pollTask(taskId, onDone) {
  const task = await fetchJSON(`/api/tasks/${taskId}`);
  renderTasks();
  if (task.state === "succeeded" || task.state === "failed") {
    onDone(task);
    return;
  }
  setTimeout(() => pollTask(taskId, onDone), 2000);
}

const taskHistory = [];

function renderTasks() {
  const container = document.getElementById("task-list");
  container.innerHTML = taskHistory
    .map(
      (t) =>
        `<div class="${t.state === "failed" ? "task-failed" : ""}">${t.type} · ${t.state}${
          t.error ? " · " + t.error : ""
        }</div>`
    )
    .join("");
}

document.getElementById("run-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    const { task_id } = await fetchJSON("/api/tasks/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: form.get("date"), provider: form.get("provider") }),
    });
    pollTask(task_id, async (task) => {
      taskHistory.unshift(task);
      renderTasks();
      if (task.state === "succeeded") {
        await loadDates();
      }
    });
  } catch (err) {
    alert("提交失败：" + err.message);
  }
});

document.getElementById("validation-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    const { task_id } = await fetchJSON("/api/tasks/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        signal_date: form.get("signal_date"),
        horizon: Number(form.get("horizon")),
        provider: "fixture",
      }),
    });
    pollTask(task_id, () => loadValidations());
  } catch (err) {
    alert("提交失败：" + err.message);
  }
});

async function loadValidations() {
  const data = await fetchJSON("/api/validations");
  document.getElementById("validation-list").innerHTML = data.validations
    .map(
      (v) =>
        `<div class="date-item" data-date="${v.signal_date}"><span>${v.signal_date}</span><span>胜率 ${
          v.win_rate == null ? "—" : v.win_rate
        }</span></div>`
    )
    .join("");
  document.querySelectorAll("#validation-list .date-item").forEach((item) => {
    item.addEventListener("click", () => loadValidationDetail(item.dataset.date));
  });
}

async function loadValidationDetail(date) {
  const snapshot = await fetchJSON(`/api/validation?date=${date}`);
  const rows = snapshot.rows
    .map(
      (r) =>
        `<tr><td>${r.rank}</td><td>${r.symbol}</td><td>${r.name}</td><td>${r.entry_state}</td><td>${
          r.forward_return == null ? "数据不足" : r.forward_return
        }</td></tr>`
    )
    .join("");
  document.getElementById("validation-detail").innerHTML = `
    <p>胜率 ${snapshot.summary.win_rate} · 平均收益 ${snapshot.summary.avg_return} · 样本 ${snapshot.summary.evaluated}</p>
    <table><thead><tr><th>排名</th><th>代码</th><th>名称</th><th>状态</th><th>收益</th></tr></thead>
    <tbody>${rows}</tbody></table>`;
}

refreshScheduler();
setInterval(refreshScheduler, 30000);
loadDates();
loadValidations();

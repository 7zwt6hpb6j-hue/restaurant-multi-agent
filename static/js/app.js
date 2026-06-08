const API = "";

const AGENT_LABELS = {
  consultation: "咨询接待",
  knowledge: "知识库问答",
  operations: "运营分析",
  complaint: "客诉审核",
  cached: "缓存命中",
  route: "意图路由",
  plan: "任务规划",
  execute: "工具调用",
  observe: "数据观察",
  replan: "重新规划",
  synthesize: "结果合成",
  rag: "RAG 检索",
  llm: "大模型推理",
  agent: "Agent 执行",
};

let currentPanel = "chat";
let sessionId = localStorage.getItem("restaurant_session_id") || "";

function $(sel) {
  return document.querySelector(sel);
}

function showPanel(name) {
  currentPanel = name;
  document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach((n) => n.classList.remove("active"));
  $(`#panel-${name}`)?.classList.add("active");
  $(`.nav-item[data-panel="${name}"]`)?.classList.add("active");

  const titles = {
    chat: ["智能对话", "SSE 流式 · 多轮记忆 · Agent 轨迹"],
    ops: ["运营看板", "营业额、热销菜品、库存预警"],
    complaint: ["客诉审核", "提交投诉内容，AI 分级处理"],
    rag: ["知识库检索", "RAG 向量检索餐饮专属知识"],
  };
  const [title, sub] = titles[name] || ["", ""];
  $("#page-title").textContent = title;
  $("#page-subtitle").textContent = sub;

  if (name === "ops") loadOperations();
}

async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.detail?.message || data.detail || data.message || `请求失败 ${res.status}`;
    throw new Error(typeof msg === "object" ? JSON.stringify(msg) : msg);
  }
  return data;
}

function extractReply(data) {
  if (!data) return "暂无回复";
  const r = data.result || data;
  return r.reply || r.answer || r.summary || r.raw || JSON.stringify(r, null, 2);
}

function escapeHtml(str) {
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML.replace(/\n/g, "<br>");
}

function addMessage(text, role, meta = "", streaming = false) {
  const div = document.createElement("div");
  div.className = `message ${role}${streaming ? " streaming" : ""}`;
  if (role === "bot") {
    const agent = meta.split(" · ")[0] || "";
    div.innerHTML =
      (agent ? `<span class="badge">${escapeHtml(agent)}</span>` : "") +
      `<div class="content">${escapeHtml(text)}</div>` +
      (meta && !streaming ? `<div class="meta">${escapeHtml(meta)}</div>` : "");
  } else {
    div.textContent = text;
  }
  const welcome = $("#messages .welcome");
  if (welcome) welcome.remove();
  $("#messages").appendChild(div);
  $("#messages").scrollTop = $("#messages").scrollHeight;
  return div;
}

function renderTraceSteps(steps) {
  const container = $("#trace-steps");
  if (!steps || !steps.length) {
    container.innerHTML = '<p class="trace-empty">发送消息后，这里将实时展示<br>Agent 调度与工具调用全过程</p>';
    return;
  }
  const phaseClass = (p) => {
    if (["route", "router"].includes(p)) return "phase-route";
    if (["rag"].includes(p)) return "phase-rag";
    if (["execute", "observe", "plan", "replan"].includes(p)) return "phase-execute";
    if (["llm", "synthesize", "agent"].includes(p)) return "phase-llm";
    return "";
  };
  container.innerHTML = steps
    .map(
      (s) => `
    <div class="trace-step ${phaseClass(s.phase)}">
      <div class="trace-step-inner">
        <div class="phase">${AGENT_LABELS[s.phase] || s.phase}${s.agent ? " · " + s.agent : ""}${s.tool ? " · " + s.tool : ""}</div>
        <div class="detail">${escapeHtml(s.detail)}</div>
        ${s.latency_ms != null ? `<div class="latency">${s.latency_ms} ms</div>` : ""}
      </div>
    </div>`
    )
    .join("");
}

async function sendChatStream() {
  const input = $("#chat-input");
  const query = input.value.trim();
  if (!query) return;

  const agent = $("#agent-select").value;
  const btn = $("#send-btn");
  btn.disabled = true;
  btn.innerHTML = '<span class="loading"></span>思考中';

  addMessage(query, "user");
  input.value = "";
  renderTraceSteps([]);

  const botDiv = addMessage("", "bot", "", true);
  const contentEl = botDiv.querySelector(".content");
  let fullText = "";
  let route = "";
  let traceId = "";

  try {
    const body = { query, session_id: sessionId || undefined };
    if (agent) body.agent = agent;

    const res = await fetch("/api/v1/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        if (!part.trim()) continue;
        const eventMatch = part.match(/^event: (\w+)/m);
        const dataMatch = part.match(/^data: (.+)$/m);
        if (!eventMatch || !dataMatch) continue;

        const event = eventMatch[1];
        const payload = JSON.parse(dataMatch[1]);

        if (event === "meta") {
          traceId = payload.trace_id || "";
          if (payload.session_id) {
            sessionId = payload.session_id;
            localStorage.setItem("restaurant_session_id", sessionId);
          }
        } else if (event === "route") {
          route = payload.route || "";
          renderTraceSteps(payload.steps || []);
        } else if (event === "token") {
          fullText += payload.content || "";
          contentEl.innerHTML = escapeHtml(fullText);
          $("#messages").scrollTop = $("#messages").scrollHeight;
        } else if (event === "done") {
          if (payload.data?.steps) renderTraceSteps(payload.data.steps);
          botDiv.classList.remove("streaming");
          const label = AGENT_LABELS[route] || route;
          const meta = document.createElement("div");
          meta.className = "meta";
          meta.textContent = `${label} · ${traceId.slice(0, 8)} · 流式`;
          botDiv.appendChild(meta);
        }
      }
    }
  } catch (e) {
    botDiv.classList.remove("streaming");
    contentEl.innerHTML = escapeHtml(`错误：${e.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "发送";
  }
}

function parseData(raw) {
  if (typeof raw === "string") return JSON.parse(raw);
  return raw;
}

async function loadOperations() {
  try {
    const [rev, hot, inv] = await Promise.all([
      api("/api/v1/operations/revenue"),
      api("/api/v1/operations/hot-dishes?top_n=5"),
      api("/api/v1/operations/inventory"),
    ]);

    const revData = parseData(rev.data);
    $("#revenue-value").textContent = `¥${Number(revData.total_amount).toLocaleString()}`;
    $("#order-count").textContent = `共 ${revData.order_count} 笔订单`;

    const dishes = parseData(hot.data);
    $("#hot-list").innerHTML = dishes
      .map(
        (d, i) =>
          `<li><span>${i + 1}. ${d.dish_name}</span><span>${d.sales_count} 份</span></li>`
      )
      .join("");

    const items = parseData(inv.data);
    $("#inv-list").innerHTML = items
      .map((i) => {
        const warn = i.need_purchase ? '<span class="warn">需采购</span>' : '<span>充足</span>';
        return `<li><span>${i.ingredient} ${i.quantity}${i.unit}</span>${warn}</li>`;
      })
      .join("");
  } catch (e) {
    $("#hot-list").innerHTML = `<li>加载失败：${e.message}</li>`;
  }
}

async function generateReport() {
  const btn = $("#report-btn");
  const box = $("#report-result");
  btn.disabled = true;
  btn.textContent = "生成中...";
  box.classList.remove("show", "error");

  try {
    const res = await api("/api/v1/operations/report", {
      method: "POST",
      body: JSON.stringify({}),
    });
    const r = res.data;
    const text = [
      r.summary || "",
      r.mode ? `[模式: ${r.mode}]` : "",
      r.highlights?.length ? `\n热销：${r.highlights.join("、")}` : "",
      r.alerts?.length ? `\n预警：${r.alerts.join("、")}` : "",
      r.purchase_suggestions?.length ? `\n采购建议：${r.purchase_suggestions.join("、")}` : "",
    ].join("");
    box.textContent = text || JSON.stringify(r, null, 2);
    box.classList.add("show");
  } catch (e) {
    box.textContent = e.message;
    box.classList.add("show", "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "生成运营简报";
  }
}

async function submitComplaint() {
  const content = $("#complaint-text").value.trim();
  if (!content) return;

  const btn = $("#complaint-btn");
  const box = $("#complaint-result");
  btn.disabled = true;
  box.classList.remove("show", "error");

  try {
    const res = await api("/api/v1/complaints/review", {
      method: "POST",
      body: JSON.stringify({ content, source: "web" }),
    });
    const r = res.data;
    box.textContent = [
      `类型：${r.category || "-"}`,
      `等级：${r.severity || "-"}`,
      `摘要：${r.summary || "-"}`,
      `建议：${r.action || "-"}`,
      r.escalate ? "⚠️ 已标记升级，需管理员复核" : "",
      r.complaint_id ? `工单号：${r.complaint_id}` : "",
    ].filter(Boolean).join("\n");
    box.classList.add("show");
  } catch (e) {
    box.textContent = e.message;
    box.classList.add("show", "error");
  } finally {
    btn.disabled = false;
  }
}

function highlightKeywords(text, query) {
  const tokens = [...new Set(query.match(/[\u4e00-\u9fff]{2,}/g) || [])];
  let html = escapeHtml(text);
  tokens.sort((a, b) => b.length - a.length).forEach((t) => {
    html = html.replace(new RegExp(escapeHtml(t), "g"), `<mark>${escapeHtml(t)}</mark>`);
  });
  return html;
}

async function searchRag() {
  const query = $("#rag-query").value.trim();
  if (!query) return;

  const btn = $("#rag-btn");
  const container = $("#rag-results");
  btn.disabled = true;
  btn.textContent = "检索中...";
  container.innerHTML = '<div class="rag-empty">正在检索知识库...</div>';

  try {
    const res = await api("/api/v1/rag/query", {
      method: "POST",
      body: JSON.stringify({ query, top_k: 5 }),
    });
    const hits = res.data?.hits || [];
    if (!hits.length) {
      container.innerHTML = '<div class="rag-empty">未检索到相关知识片段，请换个问法试试</div>';
      return;
    }
    container.innerHTML = hits
      .map((h, i) => {
        const snippet = h.snippet || h.content?.slice(0, 180) || "";
        const cat = h.category_label || h.category || "通用";
        return `
        <div class="rag-hit-card ${i === 0 ? "top-hit" : ""}">
          <div class="rag-hit-header">
            <span class="rag-hit-rank">#${i + 1}</span>
            <div class="rag-hit-meta">
              <span class="rag-hit-source">${escapeHtml(h.source || "unknown")}</span>
              <span class="rag-hit-category">${escapeHtml(cat)}</span>
            </div>
            <span class="rag-hit-score">相关度 <strong>${(h.score || 0).toFixed(3)}</strong></span>
          </div>
          <div class="rag-hit-snippet">${highlightKeywords(snippet, query)}</div>
        </div>`;
      })
      .join("");
  } catch (e) {
    container.innerHTML = `<div class="rag-empty" style="color:#dc2626">检索失败：${escapeHtml(e.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "🔍 RAG 检索";
  }
}

async function checkHealth() {
  const el = $("#status-dot");
  try {
    const res = await api("/health");
    el.classList.add("online");
    $("#status-text").textContent = `服务在线 · ${res.store_id}`;
  } catch {
    el.classList.remove("online");
    $("#status-text").textContent = "服务离线";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => showPanel(btn.dataset.panel));
  });

  $("#send-btn").addEventListener("click", sendChatStream);
  $("#chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendChatStream();
  });

  document.querySelectorAll(".quick-prompts button").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("#chat-input").value = btn.dataset.prompt;
      sendChatStream();
    });
  });

  $("#report-btn").addEventListener("click", generateReport);
  $("#complaint-btn").addEventListener("click", submitComplaint);
  $("#rag-btn").addEventListener("click", searchRag);

  checkHealth();
  showPanel("chat");
});

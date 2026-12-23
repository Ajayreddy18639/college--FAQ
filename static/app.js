const STORAGE_KEY = "raghu_ai_conversations_v1";

const QUICK_QUESTIONS = [
  ["🎓 Admissions", "How can I get admission?"],
  ["💰 Fees", "What are the college fees?"],
  ["🏢 Departments", "What departments are available?"],
  ["📚 Subjects", "What are the subjects of CSE department?"],
  ["💼 Placements", "Tell me about placements."],
  ["🏠 Hostel", "What hostel facilities are available?"],
  ["🚌 Transport", "Are college buses available?"],
  ["🏅 Scholarships", "What scholarships are available?"],
];

const SUGGESTED_QUESTIONS = [
  "How can I get admission?",
  "What is Category B admission?",
  "What documents are required?",
  "What are CSE subjects?",
  "Show ECE 3rd semester subjects",
  "What are placement opportunities?",
  "What scholarships are available?",
];

const SOURCE_LABELS = {
  gemini: "✨ Gemini AI",
  local_faq: "📚 College Knowledge Base",
  greeting: "👋 Assistant",
  fallback: "ℹ️ Info",
};

let state = {
  conversations: loadConversations(),
  activeChatId: null,
  search: "",
  busy: false,
};

if (!state.conversations.length) {
  createNewChat(false);
} else {
  state.activeChatId = state.conversations[0].id;
}

const el = {
  sidebar: document.getElementById("sidebar"),
  sidebarBackdrop: document.getElementById("sidebarBackdrop"),
  openSidebarBtn: document.getElementById("openSidebarBtn"),
  closeSidebarBtn: document.getElementById("closeSidebarBtn"),
  newChatBtn: document.getElementById("newChatBtn"),
  historySearch: document.getElementById("historySearch"),
  historyList: document.getElementById("historyList"),
  clearAllBtn: document.getElementById("clearAllBtn"),
  clearConfirmBox: document.getElementById("clearConfirmBox"),
  confirmClearBtn: document.getElementById("confirmClearBtn"),
  cancelClearBtn: document.getElementById("cancelClearBtn"),
  engineStatus: document.getElementById("engineStatus"),
  engineStatusText: document.getElementById("engineStatusText"),
  metricConversations: document.getElementById("metricConversations"),
  metricQuestions: document.getElementById("metricQuestions"),
  chatForm: document.getElementById("chatForm"),
  questionInput: document.getElementById("questionInput"),
  sendBtn: document.getElementById("sendBtn"),
  chatArea: document.getElementById("chatArea"),
  quickGrid: document.getElementById("quickGrid"),
  suggestionGrid: document.getElementById("suggestionGrid"),
};

function generateId() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return "chat_" + Date.now() + "_" + Math.random().toString(16).slice(2);
}

function loadConversations() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveConversations() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.conversations));
  } catch {
    // Ignore storage quota issues gracefully.
  }
}

function createNewChat(shouldRender = true) {
  const now = new Date().toISOString();
  const chat = {
    id: generateId(),
    title: "New Chat",
    messages: [],
    created_at: now,
    updated_at: now,
  };
  state.conversations.unshift(chat);
  state.activeChatId = chat.id;
  saveConversations();
  if (shouldRender) renderAll();
  closeSidebar();
}

function getActiveChat() {
  let chat = state.conversations.find((c) => c.id === state.activeChatId);
  if (!chat) {
    createNewChat(false);
    chat = state.conversations[0];
  }
  return chat;
}

function deleteChat(chatId) {
  state.conversations = state.conversations.filter((c) => c.id !== chatId);
  if (!state.conversations.length) {
    createNewChat(false);
  } else if (state.activeChatId === chatId) {
    state.activeChatId = state.conversations[0].id;
  }
  saveConversations();
  renderAll();
}

function getDateGroup(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Older";
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const target = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const diffDays = Math.round((today - target) / 86400000);
  if (diffDays <= 0) return "Today";
  if (diffDays === 1) return "Yesterday";
  if (diffDays <= 7) return "Previous 7 Days";
  return "Older";
}

/* Safe HTML escape + lightweight Markdown renderer */
function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderInline(text) {
  let out = escapeHtml(text);
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  return out;
}

function renderMarkdown(raw) {
  const text = String(raw || "").replace(/\r\n/g, "\n");
  const blocks = [];
  let codeBlock = null;
  let tableRows = [];
  let listType = null;
  let listItems = [];

  function flushList() {
    if (!listType) return;
    blocks.push(`<${listType}>${listItems.map((i) => `<li>${renderInline(i)}</li>`).join("")}</${listType}>`);
    listType = null;
    listItems = [];
  }

  function flushTable() {
    if (!tableRows.length) return;
    const rows = tableRows.filter((r) => !/^\s*\|?[\s:-]+\|[\s|:-]*$/.test(r));
    if (rows.length) {
      const parseRow = (r) =>
        r.replace(/^\s*\|/, "").replace(/\|\s*$/, "").split("|").map((c) => c.trim());
      const head = parseRow(rows[0]);
      const body = rows.slice(1).map(parseRow);
      let html = '<div class="table-scroll"><table><thead><tr>';
      html += head.map((c) => `<th>${renderInline(c)}</th>`).join("");
      html += "</tr></thead><tbody>";
      body.forEach((row) => {
        html += "<tr>" + row.map((c) => `<td>${renderInline(c)}</td>`).join("") + "</tr>";
      });
      html += "</tbody></table></div>";
      blocks.push(html);
    }
    tableRows = [];
  }

  const lines = text.split("\n");
  for (const line of lines) {
    if (line.trim().startsWith("```")) {
      flushList();
      flushTable();
      if (codeBlock === null) {
        codeBlock = [];
      } else {
        blocks.push(`<pre><code>${escapeHtml(codeBlock.join("\n"))}</code></pre>`);
        codeBlock = null;
      }
      continue;
    }

    if (codeBlock !== null) {
      codeBlock.push(line);
      continue;
    }

    if (line.includes("|") && line.trim().startsWith("|")) {
      flushList();
      tableRows.push(line);
      continue;
    } else {
      flushTable();
    }

    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      continue;
    }

    const heading = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      flushList();
      const level = heading[1].length;
      blocks.push(`<h${level}>${renderInline(heading[2])}</h${level}>`);
      continue;
    }

    const bullet = trimmed.match(/^[-*•]\s+(.+)$/);
    if (bullet) {
      if (listType !== "ul") {
        flushList();
        listType = "ul";
      }
      listItems.push(bullet[1]);
      continue;
    }

    const numbered = trimmed.match(/^\d+\.\s+(.+)$/);
    if (numbered) {
      if (listType !== "ol") {
        flushList();
        listType = "ol";
      }
      listItems.push(numbered[1]);
      continue;
    }

    flushList();
    blocks.push(`<p>${renderInline(trimmed)}</p>`);
  }

  if (codeBlock !== null) {
    blocks.push(`<pre><code>${escapeHtml(codeBlock.join("\n"))}</code></pre>`);
  }
  flushList();
  flushTable();

  return blocks.join("");
}

/* Rendering */
function renderHistory() {
  const query = state.search.toLowerCase().trim();
  const saved = state.conversations.filter((chat) => {
    if (!chat.messages.length) return false;
    if (!query) return true;
    return (
      chat.title.toLowerCase().includes(query) ||
      chat.messages.some((m) => m.content.toLowerCase().includes(query))
    );
  });

  if (!saved.length) {
    el.historyList.innerHTML = '<p class="history-empty">No conversations found.</p>';
    return;
  }

  const order = ["Today", "Yesterday", "Previous 7 Days", "Older"];
  el.historyList.innerHTML = "";

  for (const group of order) {
    const groupChats = saved.filter((c) => getDateGroup(c.updated_at) === group);
    if (!groupChats.length) continue;

    const label = document.createElement("div");
    label.className = "history-group-label";
    label.textContent = group;
    el.historyList.appendChild(label);

    for (const chat of groupChats) {
      const row = document.createElement("div");
      row.className = "history-item" + (chat.id === state.activeChatId ? " active" : "");

      const btn = document.createElement("button");
      btn.className = "history-btn";
      btn.title = chat.title;
      btn.textContent = (chat.id === state.activeChatId ? "● " : "💬 ") + chat.title;
      btn.addEventListener("click", () => {
        state.activeChatId = chat.id;
        renderAll();
        closeSidebar();
      });

      const del = document.createElement("button");
      del.className = "history-delete";
      del.title = "Delete conversation";
      del.textContent = "✕";
      del.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteChat(chat.id);
      });

      row.appendChild(btn);
      row.appendChild(del);
      el.historyList.appendChild(row);
    }
  }
}

function renderMetrics() {
  const totalChats = state.conversations.filter((c) => c.messages.length).length;
  const totalQuestions = state.conversations.reduce(
    (sum, c) => sum + c.messages.filter((m) => m.role === "user").length,
    0
  );
  el.metricConversations.textContent = String(totalChats);
  el.metricQuestions.textContent = String(totalQuestions);
}

function renderChat() {
  const chat = getActiveChat();

  if (!chat.messages.length && !state.busy) {
    el.chatArea.innerHTML = `
      <div class="welcome-card">
        <h3>👋 Welcome to Raghu AI!</h3>
        <p>Hello! I'm your Raghu Engineering College student helpdesk assistant. You can ask college-related questions or just start a normal conversation.</p>
        <p><strong>Try:</strong> Hi, Who are you?, What are CSE 3rd semester subjects?, What are the Category B fees?</p>
      </div>
    `;
    return;
  }

  el.chatArea.innerHTML = "";
  for (const msg of chat.messages) {
    const card = document.createElement("article");
    card.className = `message ${msg.role}`;

    const header = document.createElement("div");
    header.className = "message-header";
    const who = document.createElement("span");
    who.textContent = msg.role === "user" ? "👤 You" : "🎓 Raghu AI";
    header.appendChild(who);

    if (msg.role === "assistant" && msg.source) {
      const badge = document.createElement("span");
      badge.className = "source-tag";
      badge.textContent = SOURCE_LABELS[msg.source] || "Raghu AI";
      header.appendChild(badge);
    }

    const body = document.createElement("div");
    body.className = "message-body";
    if (msg.role === "user") {
      body.innerHTML = `<p>${escapeHtml(msg.content)}</p>`;
    } else {
      body.innerHTML = renderMarkdown(msg.content);
    }

    card.appendChild(header);
    card.appendChild(body);
    el.chatArea.appendChild(card);
  }

  if (state.busy) {
    const loading = document.createElement("article");
    loading.className = "message assistant";
    loading.innerHTML = `
      <div class="message-header"><span>🎓 Raghu AI</span><span class="source-tag">Thinking…</span></div>
      <div class="typing-indicator"><span></span><span></span><span></span></div>
    `;
    el.chatArea.appendChild(loading);
    loading.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function renderButtons() {
  el.quickGrid.innerHTML = "";
  for (const [label, question] of QUICK_QUESTIONS) {
    const btn = document.createElement("button");
    btn.className = "quick-btn";
    btn.textContent = label;
    btn.addEventListener("click", () => askQuestion(question));
    el.quickGrid.appendChild(btn);
  }

  el.suggestionGrid.innerHTML = "";
  for (const question of SUGGESTED_QUESTIONS) {
    const btn = document.createElement("button");
    btn.className = "suggestion-btn";
    btn.textContent = question;
    btn.addEventListener("click", () => askQuestion(question));
    el.suggestionGrid.appendChild(btn);
  }
}

function renderAll() {
  renderHistory();
  renderMetrics();
  renderChat();
}

/* API */
async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) throw new Error("Health check failed");
    const data = await res.json();
    if (data.ai_configured) {
      el.engineStatus.classList.add("ai-on");
      el.engineStatusText.textContent = `Gemini AI active`;
    } else {
      el.engineStatus.classList.remove("ai-on");
      el.engineStatusText.textContent = "Knowledge Base mode";
    }
  } catch {
    el.engineStatus.classList.remove("ai-on");
    el.engineStatusText.textContent = "Connecting...";
  }
}

async function askQuestion(rawQuestion) {
  const question = String(rawQuestion || "").trim();
  if (!question || state.busy) return;

  const chat = getActiveChat();
  const previousHistory = chat.messages.slice(-10).map((m) => ({
    role: m.role,
    content: m.content,
  }));

  chat.messages.push({ role: "user", content: question });
  if (chat.title === "New Chat") {
    chat.title = question.length > 38 ? question.slice(0, 38) + "..." : question;
  }
  chat.updated_at = new Date().toISOString();

  state.conversations = [chat, ...state.conversations.filter((c) => c.id !== chat.id)];
  state.busy = true;
  el.sendBtn.disabled = true;
  el.questionInput.value = "";
  saveConversations();
  renderAll();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history: previousHistory }),
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Unable to get a response right now.");
    }

    chat.messages.push({
      role: "assistant",
      content: data.answer || "I couldn't generate an answer right now.",
      source: data.source || "fallback",
    });

    if (typeof data.ai_configured === "boolean") {
      el.engineStatus.classList.toggle("ai-on", data.ai_configured);
      el.engineStatusText.textContent = data.ai_configured
        ? "Gemini AI active"
        : "Knowledge Base mode";
    }
  } catch (err) {
    chat.messages.push({
      role: "assistant",
      content: `Sorry, something went wrong while contacting the server: ${err.message}`,
      source: "fallback",
    });
  } finally {
    chat.updated_at = new Date().toISOString();
    state.busy = false;
    el.sendBtn.disabled = false;
    saveConversations();
    renderAll();

    const cards = el.chatArea.querySelectorAll(".message.assistant");
    if (cards.length) {
      cards[cards.length - 1].scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }
}

/* Mobile Sidebar */
function openSidebar() {
  el.sidebar.classList.add("open");
  el.sidebarBackdrop.classList.remove("hidden");
}

function closeSidebar() {
  el.sidebar.classList.remove("open");
  el.sidebarBackdrop.classList.add("hidden");
}

/* Events */
el.chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  askQuestion(el.questionInput.value);
});

el.newChatBtn.addEventListener("click", () => createNewChat(true));
el.historySearch.addEventListener("input", (e) => {
  state.search = e.target.value;
  renderHistory();
});

el.clearAllBtn.addEventListener("click", () => {
  el.clearConfirmBox.classList.remove("hidden");
});
el.cancelClearBtn.addEventListener("click", () => {
  el.clearConfirmBox.classList.add("hidden");
});
el.confirmClearBtn.addEventListener("click", () => {
  el.clearConfirmBox.classList.add("hidden");
  state.conversations = [];
  createNewChat(true);
});

el.openSidebarBtn.addEventListener("click", openSidebar);
el.closeSidebarBtn.addEventListener("click", closeSidebar);
el.sidebarBackdrop.addEventListener("click", closeSidebar);

/* Init */
renderButtons();
renderAll();
checkHealth();

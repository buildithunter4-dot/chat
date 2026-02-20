(() => {
  const API = localStorage.getItem("api_base") || window.location.origin;
  let accessToken = null;
  let refreshToken = null;
  let currentUser = null;
  let conversations = [];
  let activeConvId = null;
  let ws = null;
  let typingTimeout = null;

  // DOM refs
  const $ = (s) => document.querySelector(s);
  const authScreen = $("#auth-screen");
  const chatScreen = $("#chat-screen");
  const loginForm = $("#login-form");
  const registerForm = $("#register-form");
  const loginError = $("#login-error");
  const registerError = $("#register-error");
  const convList = $("#conversation-list");
  const chatArea = $("#chat-area");
  const noChat = $("#no-chat");
  const chatTitle = $("#chat-title");
  const messagesEl = $("#messages");
  const msgForm = $("#message-form");
  const msgInput = $("#message-input");
  const fileInput = $("#file-input");
  const typingEl = $("#typing-indicator");
  const currentUserEl = $("#current-user");
  const dmModal = $("#dm-modal");
  const groupModal = $("#group-modal");

  // ---- API helpers ----
  async function api(path, opts = {}) {
    const headers = opts.headers || {};
    if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
    if (!(opts.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }
    const res = await fetch(`${API}${path}`, { ...opts, headers });
    if (res.status === 401 && refreshToken) {
      const ok = await doRefresh();
      if (ok) return api(path, opts);
    }
    return res;
  }

  async function doRefresh() {
    try {
      const res = await fetch(`${API}/api/auth/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: refreshToken }),
      });
      if (res.ok) {
        const data = await res.json();
        accessToken = data.access;
        return true;
      }
    } catch (_) {}
    logout();
    return false;
  }

  // ---- Auth ----
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      loginForm.classList.toggle("hidden", tab.dataset.tab !== "login");
      registerForm.classList.toggle("hidden", tab.dataset.tab !== "register");
      loginError.textContent = "";
      registerError.textContent = "";
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.textContent = "";
    const username = $("#login-username").value.trim();
    const password = $("#login-password").value;
    try {
      const res = await fetch(`${API}/api/auth/login/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        loginError.textContent = data.detail || JSON.stringify(data);
        return;
      }
      accessToken = data.access;
      refreshToken = data.refresh;
      await loadMe();
      showChat();
    } catch (err) {
      loginError.textContent = "Network error";
    }
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    registerError.textContent = "";
    const username = $("#reg-username").value.trim();
    const email = $("#reg-email").value.trim();
    const password = $("#reg-password").value;
    try {
      const res = await fetch(`${API}/api/auth/register/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        registerError.textContent = Object.values(data).flat().join("; ");
        return;
      }
      registerError.style.color = "#4caf50";
      registerError.textContent = "Registered! Please login.";
      document.querySelector('[data-tab="login"]').click();
    } catch (err) {
      registerError.textContent = "Network error";
    }
  });

  async function loadMe() {
    const res = await api("/api/auth/me/");
    if (res.ok) currentUser = await res.json();
  }

  function logout() {
    if (refreshToken) {
      api("/api/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh: refreshToken }),
      }).catch(() => {});
    }
    accessToken = null;
    refreshToken = null;
    currentUser = null;
    conversations = [];
    activeConvId = null;
    if (ws) { ws.close(); ws = null; }
    chatScreen.classList.add("hidden");
    authScreen.classList.remove("hidden");
    chatScreen.classList.remove("chat-open");
  }

  $("#logout-btn").addEventListener("click", logout);

  // ---- Chat screen ----
  function showChat() {
    authScreen.classList.add("hidden");
    chatScreen.classList.remove("hidden");
    currentUserEl.textContent = currentUser ? currentUser.username : "";
    loadConversations();
    connectWS();
  }

  async function loadConversations() {
    const res = await api("/api/conversations/");
    if (!res.ok) return;
    conversations = await res.json();
    if (Array.isArray(conversations.results)) conversations = conversations.results;
    renderConversations();
  }

  function renderConversations() {
    convList.innerHTML = "";
    const sorted = [...conversations].sort(
      (a, b) => new Date(b.last_message_at || b.created_at) - new Date(a.last_message_at || a.created_at)
    );
    sorted.forEach((c) => {
      const div = document.createElement("div");
      div.className = "conv-item" + (c.id === activeConvId ? " active" : "");
      const title = c.title || (c.type === "dm" ? `DM #${c.id.slice(0, 8)}` : `Group #${c.id.slice(0, 8)}`);
      const time = c.last_message_at ? new Date(c.last_message_at).toLocaleString() : "";
      div.innerHTML = `<div class="conv-title">${esc(title)}</div><div class="conv-meta">${c.type} &middot; ${time}</div>`;
      div.addEventListener("click", () => openConversation(c));
      convList.appendChild(div);
    });
  }

  async function openConversation(conv) {
    activeConvId = conv.id;
    chatScreen.classList.add("chat-open");
    noChat.classList.add("hidden");
    chatArea.classList.remove("hidden");
    chatTitle.textContent = conv.title || (conv.type === "dm" ? `DM #${conv.id.slice(0, 8)}` : `Group #${conv.id.slice(0, 8)}`);
    renderConversations();
    await loadMessages(conv.id);
  }

  // back on mobile
  $(".chat-header").addEventListener("click", () => {
    if (window.innerWidth <= 640) {
      chatScreen.classList.remove("chat-open");
      noChat.classList.remove("hidden");
      chatArea.classList.add("hidden");
      activeConvId = null;
      renderConversations();
    }
  });

  async function loadMessages(convId) {
    messagesEl.innerHTML = "";
    const res = await api(`/api/conversations/${convId}/messages/?limit=50`);
    if (!res.ok) return;
    const data = await res.json();
    const msgs = data.results || data;
    msgs.forEach((m) => appendMessage(m));
    scrollBottom();
  }

  function appendMessage(m) {
    if (m.kind === "system") {
      const div = document.createElement("div");
      div.className = "msg-system";
      div.textContent = m.body;
      messagesEl.appendChild(div);
      return;
    }
    const isMe = currentUser && m.sender && m.sender.id === currentUser.id;
    const div = document.createElement("div");
    div.className = "msg " + (isMe ? "me" : "other");
    div.dataset.id = m.id;

    let html = "";
    if (!isMe && m.sender) html += `<div class="msg-sender">${esc(m.sender.username)}</div>`;
    html += `<div class="msg-body">${esc(m.body)}</div>`;
    if (m.attachments && m.attachments.length) {
      m.attachments.forEach((a) => {
        html += `<div class="msg-attachment">${esc(a.original_name)} (${formatSize(a.size)})</div>`;
      });
    }
    html += `<div class="msg-time">${new Date(m.created_at).toLocaleTimeString()}</div>`;
    div.innerHTML = html;
    messagesEl.appendChild(div);
  }

  function scrollBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  // ---- Send message ----
  msgForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!activeConvId) return;
    const body = msgInput.value.trim();
    const file = fileInput.files[0];
    if (!body && !file) return;

    const clientMsgId = crypto.randomUUID ? crypto.randomUUID() : Date.now().toString();

    if (file) {
      const fd = new FormData();
      fd.append("body", body);
      fd.append("client_msg_id", clientMsgId);
      fd.append("file", file);
      await api(`/api/conversations/${activeConvId}/messages-with-attachment/`, { method: "POST", body: fd });
      fileInput.value = "";
    } else {
      await api(`/api/conversations/${activeConvId}/messages/`, {
        method: "POST",
        body: JSON.stringify({ body, client_msg_id: clientMsgId }),
      });
    }
    msgInput.value = "";
    msgInput.focus();
  });

  // Typing indicator (send via WS)
  msgInput.addEventListener("input", () => {
    if (!activeConvId || !ws) return;
    ws.send(JSON.stringify({ type: "typing", data: { conversation_id: activeConvId, is_typing: true } }));
    clearTimeout(typingTimeout);
    typingTimeout = setTimeout(() => {
      ws.send(JSON.stringify({ type: "typing", data: { conversation_id: activeConvId, is_typing: false } }));
    }, 2000);
  });

  // ---- WebSocket ----
  function connectWS() {
    if (ws) ws.close();
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = new URL(API).host || window.location.host;
    ws = new WebSocket(`${proto}//${host}/ws/chat/?token=${accessToken}`);

    ws.onmessage = (ev) => {
      try {
        const payload = JSON.parse(ev.data);
        handleWSEvent(payload);
      } catch (_) {}
    };

    ws.onclose = () => {
      setTimeout(() => {
        if (accessToken) connectWS();
      }, 3000);
    };
  }

  function handleWSEvent(payload) {
    const { type, data } = payload;

    if (type === "new_message") {
      if (data.conversation_id === activeConvId) {
        const exists = messagesEl.querySelector(`[data-id="${data.message.id}"]`);
        if (!exists) {
          appendMessage(data.message);
          scrollBottom();
        }
      }
      loadConversations();
    }

    if (type === "typing_indicator") {
      if (data.conversation_id === activeConvId && currentUser && data.user_id !== currentUser.id) {
        typingEl.textContent = data.is_typing ? "typing..." : "";
        typingEl.classList.toggle("hidden", !data.is_typing);
      }
    }
  }

  // ---- Modals ----
  $("#new-dm-btn").addEventListener("click", () => dmModal.classList.remove("hidden"));
  $("#dm-cancel").addEventListener("click", () => {
    dmModal.classList.add("hidden");
    $("#dm-error").textContent = "";
  });

  $("#dm-create").addEventListener("click", async () => {
    const uid = $("#dm-user-id").value.trim();
    if (!uid) return;
    const res = await api("/api/conversations/dm/", {
      method: "POST",
      body: JSON.stringify({ user_id: parseInt(uid) }),
    });
    if (!res.ok) {
      const d = await res.json();
      $("#dm-error").textContent = d.detail || JSON.stringify(d);
      return;
    }
    const conv = await res.json();
    dmModal.classList.add("hidden");
    $("#dm-user-id").value = "";
    await loadConversations();
    openConversation(conv);
  });

  $("#new-group-btn").addEventListener("click", () => groupModal.classList.remove("hidden"));
  $("#group-cancel").addEventListener("click", () => {
    groupModal.classList.add("hidden");
    $("#group-error").textContent = "";
  });

  $("#group-create").addEventListener("click", async () => {
    const title = $("#group-title").value.trim();
    const ids = $("#group-members").value.split(",").map((s) => parseInt(s.trim())).filter((n) => !isNaN(n));
    const res = await api("/api/conversations/groups/", {
      method: "POST",
      body: JSON.stringify({ title, member_ids: ids }),
    });
    if (!res.ok) {
      const d = await res.json();
      $("#group-error").textContent = d.detail || JSON.stringify(d);
      return;
    }
    const conv = await res.json();
    groupModal.classList.add("hidden");
    $("#group-title").value = "";
    $("#group-members").value = "";
    await loadConversations();
    openConversation(conv);
  });

  // ---- Utilities ----
  function esc(s) {
    if (!s) return "";
    const d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function formatSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / 1048576).toFixed(1) + " MB";
  }
})();

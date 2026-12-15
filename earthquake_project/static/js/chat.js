(function () {
  "use strict";

  function $(id) {
    return document.getElementById(id);
  }

  var panel = $("chat");
  var topBtn = $("btn-open-chat");
  var statusEl = $("chat-status");
  var logEl = $("chat-log");
  var emptyEl = $("chat-empty");
  var form = $("chat-form");
  var input = $("chat-input");
  var sendBtn = $("chat-send");
  var clearBtn = $("chat-clear");
  var closeBtn = $("chat-close");

  var history = [];
  var sending = false;
  var lastOpener = null;

  function openChat(opener) {
    lastOpener = opener || topBtn;
    panel.hidden = false;
    if (topBtn) topBtn.setAttribute("aria-expanded", "true");
    setTimeout(function () { input.focus(); }, 20);
  }

  function closeChat() {
    if (panel.hidden) return;
    panel.hidden = true;
    if (topBtn) topBtn.setAttribute("aria-expanded", "false");
    var target = (lastOpener && document.body.contains(lastOpener)) ? lastOpener : topBtn;
    if (target && typeof target.focus === "function") target.focus();
  }

  document.querySelectorAll("[data-open-chat]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (btn === topBtn && !panel.hidden) closeChat();
      else openChat(btn);
    });
  });

  closeBtn.addEventListener("click", closeChat);

  panel.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      e.stopPropagation();
      closeChat();
    }
  });

  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!sending) form.requestSubmit();
    }
  });

  document.querySelectorAll("#suggests .suggest").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (sending) return;
      sendPendingTurn(btn.textContent.trim(), true);
    });
  });

  clearBtn.addEventListener("click", function () {
    if (sending) return;
    history = [];
    Array.prototype.slice.call(logEl.querySelectorAll(".msg")).forEach(function (n) {
      n.remove();
    });
    emptyEl.hidden = false;
    input.focus();
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (sending) return;
    var text = input.value.trim();
    if (!text) {
      input.focus();
      return;
    }
    input.value = "";
    sendPendingTurn(text, true);
  });

  function renderFormattedText(container, text) {
    var lines = String(text || "").split(/\r?\n/);
    var currentList = null;
    lines.forEach(function (raw) {
      var line = raw.trim();
      if (!line) {
        currentList = null;
        return;
      }
      var bullet = line.match(/^[-*•]\s+(.+)$/);
      if (bullet) {
        if (!currentList) {
          currentList = document.createElement("ul");
          container.appendChild(currentList);
        }
        var li = document.createElement("li");
        li.textContent = bullet[1];
        currentList.appendChild(li);
      } else {
        currentList = null;
        var p = document.createElement("p");
        p.textContent = line;
        container.appendChild(p);
      }
    });
  }

  function appendBubble(cls, text) {
    emptyEl.hidden = true;
    var div = document.createElement("div");
    div.className = "msg " + cls;
    renderFormattedText(div, text);
    logEl.appendChild(div);
    logEl.scrollTop = logEl.scrollHeight;
    return div;
  }

  function appendErrorBubble(errMsg, retryQuestion) {
    emptyEl.hidden = true;
    var div = document.createElement("div");
    div.className = "msg msg-err";
    var title = document.createElement("strong");
    title.textContent = "Permintaan belum berhasil";
    var body = document.createElement("p");
    body.textContent = errMsg;
    var retry = document.createElement("button");
    retry.type = "button";
    retry.className = "btn btn-outline btn-compact";
    retry.textContent = "Coba kirim ulang";
    retry.addEventListener("click", function () {
      if (sending) return;
      div.remove();
      sendPendingTurn(retryQuestion, false);
    });
    div.appendChild(title);
    div.appendChild(body);
    div.appendChild(retry);
    logEl.appendChild(div);
    logEl.scrollTop = logEl.scrollHeight;
  }

  function sendPendingTurn(question, pushUserBubble) {
    sending = true;
    sendBtn.disabled = true;
    clearBtn.disabled = true;

    if (pushUserBubble) {
      appendBubble("msg-user", question);
      history.push({ role: "user", content: question });
    } else if (!history.length || history[history.length - 1].role !== "user") {
      history.push({ role: "user", content: question });
    }

    var waitEl = appendBubble("msg-ai msg-wait", "Menyusun jawaban dari materi dan log simulasi...");

    window.EWS.api("/api/chat", {
      method: "POST",
      body: { messages: history },
    }).then(function (data) {
      waitEl.remove();
      var answer = (data && data.text) || "Tidak ada jawaban.";
      history.push({ role: "assistant", content: answer });
      appendBubble("msg-ai", answer);
    }).catch(function (err) {
      waitEl.remove();
      appendErrorBubble(err.message || "Gagal menghubungi layanan AI.", question);
    }).finally(function () {
      sending = false;
      sendBtn.disabled = false;
      clearBtn.disabled = false;
    });
  }

  window.addEventListener("ews:meta", function (e) {
    var meta = (e && e.detail) || {};
    if (meta.ai_available) {
      statusEl.dataset.state = "on";
      statusEl.textContent = "Terhubung ke Groq (" + meta.ai_model + ")";
    } else {
      statusEl.dataset.state = "off";
      statusEl.textContent = "Nonaktif: isi GROQ_API_KEY di .env";
    }
  });
})();

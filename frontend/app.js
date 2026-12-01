import { buildXRayDrawer, renderAnswerWithCitations } from "./xray.js";

// Point to http://localhost:8000 locally; update to your Render URL after cloud deployment
const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API_BASE_URL = isLocal
  ? "http://localhost:8000"
  : "https://sunny-ai-portfolio-api.onrender.com/";

const chatFeed = document.getElementById("chat-feed");
const chatForm = document.getElementById("chat-form");
const queryInput = document.getElementById("query-input");
const sendBtn = document.getElementById("send-btn");
const statusBadge = document.getElementById("backend-status");
const starterChips = document.getElementById("starter-chips");

const conversationHistory = [];

async function warmUpBackend() {
  const slowTimer = setTimeout(() => {
    statusBadge.textContent = "Warming up free-tier backend (~30s)...";
  }, 2000);

  try {
    const res = await fetch(`${API_BASE_URL}/health`);
    clearTimeout(slowTimer);
    if (!res.ok) throw new Error("Health check failed");
    const data = await res.json();
    statusBadge.textContent = `Online • ${data.docs_indexed} docs (${data.vectors_indexed} chunks)`;
    statusBadge.className = "status-badge status-ready";
  } catch {
    clearTimeout(slowTimer);
    statusBadge.textContent = "Backend unreachable (check port 8000)";
  }
}

function appendUserBubble(text) {
  const div = document.createElement("div");
  div.className = "msg msg-user";
  div.textContent = text;
  chatFeed.appendChild(div);
  chatFeed.scrollTop = chatFeed.scrollHeight;
}

function createAssistantBubble() {
  const wrapper = document.createElement("div");
  wrapper.className = "msg msg-assistant";
  const answerEl = document.createElement("div");
  answerEl.textContent = "Retrieving context...";
  wrapper.appendChild(answerEl);
  chatFeed.appendChild(wrapper);
  chatFeed.scrollTop = chatFeed.scrollHeight;
  return { wrapper, answerEl };
}

async function sendQuery(query) {
  appendUserBubble(query);
  queryInput.value = "";
  sendBtn.disabled = true;

  const { wrapper, answerEl } = createAssistantBubble();
  let accumulatedText = "";
  let latestTrace = null;

  try {
    const response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        history: conversationHistory.slice(-6),
      }),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";

      for (const frame of frames) {
        const eventMatch = frame.match(/^event:\s*(.+)$/m);
        const dataMatch = frame.match(/^data:\s*(.+)$/m);
        if (!eventMatch || !dataMatch) continue;

        const eventName = eventMatch[1].trim();
        const payload = JSON.parse(dataMatch[1]);

        if (eventName === "trace") {
          latestTrace = payload;
        } else if (eventName === "token") {
          accumulatedText += payload.text;
          answerEl.innerHTML = renderAnswerWithCitations(accumulatedText);
          chatFeed.scrollTop = chatFeed.scrollHeight;
        } else if (eventName === "done" && latestTrace) {
          wrapper.appendChild(buildXRayDrawer(latestTrace, payload));
        } else if (eventName === "error") {
          answerEl.textContent = payload.message;
        }
      }
    }

    if (accumulatedText) {
      conversationHistory.push(
        { role: "user", content: query },
        { role: "assistant", content: accumulatedText }
      );
    }
  } catch (err) {
    answerEl.textContent = `Error: ${err.message}`;
  } finally {
    sendBtn.disabled = false;
    queryInput.focus();
  }
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = queryInput.value.trim();
  if (q) sendQuery(q);
});

starterChips.addEventListener("click", (e) => {
  const btn = e.target.closest(".chip");
  if (btn && !sendBtn.disabled) {
    sendQuery(btn.dataset.query);
  }
});

warmUpBackend();
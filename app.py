"""
Mini AI - Web Version
Flask backend for Render deployment
"""

from flask import Flask, request, jsonify, render_template_string
import urllib.request
import urllib.parse
import urllib.error
import json
import re
import os
from datetime import datetime

app = Flask(__name__)

OPENROUTER_KEY = os.environ.get("OPENROUTER_KEY", "YOUR_KEY_HERE")
MEMORY_FILE = "memory.json"

SYSTEM = (
    f"You are Mini AI, a smart and friendly personal assistant. "
    f"Today is {datetime.now().strftime('%B %d, %Y')}. "
    f"You remember everything from past and current conversations. "
    f"Be helpful, concise, and a little witty. "
    f"If web search results are given, use them to answer accurately."
)

SEARCH_WORDS = ["search", "look up", "find", "what is", "who is",
                "latest", "news", "today", "current", "tell me about",
                "how to", "price", "when", "where"]

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []

def save_memory(memory):
    try:
        with open(MEMORY_FILE, "w") as f:
            json.dump(memory[-40:], f, indent=2)
    except Exception:
        pass

def search(query):
    try:
        url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            html = r.read().decode("utf-8", errors="ignore")
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
        titles   = re.findall(r'class="result__a"[^>]*>(.*?)</a>', html, re.DOTALL)
        def strip(s): return re.sub(r'<[^>]+>', '', s).strip()
        results = [f"- {strip(t)}: {strip(s)}" for t, s in zip(titles[:4], snippets[:4]) if strip(t)]
        return "\n".join(results)
    except Exception:
        return ""

def should_search(msg):
    return any(w in msg.lower() for w in SEARCH_WORDS)

def ask_ai(messages):
    payload = json.dumps({
        "model": "openrouter/auto",
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1024,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENROUTER_KEY}",
            "HTTP-Referer": "https://mini-ai.onrender.com",
            "X-Title": "Mini AI"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        return f"API Error {e.code}: {e.read().decode()[:200]}"
    except Exception as e:
        return f"Error: {e}"

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Mini AI</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&display=swap');
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #0d0d0d; color: #e0e0e0; font-family: 'JetBrains Mono', monospace; height: 100vh; display: flex; flex-direction: column; }
  #header { background: #111; padding: 14px 20px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #222; }
  #header h1 { color: #00ff99; font-size: 1.3rem; }
  #mem-count { color: #555; font-size: 0.8rem; }
  #chat { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 14px; }
  .msg { max-width: 80%; padding: 12px 16px; border-radius: 12px; font-size: 0.92rem; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
  .you { background: #1a2e1a; color: #00ff99; align-self: flex-end; border-bottom-right-radius: 3px; }
  .ai { background: #1a1a1a; color: #e0e0e0; align-self: flex-start; border-bottom-left-radius: 3px; }
  .system { color: #444; font-size: 0.78rem; align-self: center; font-style: italic; }
  #status { color: #f0a500; font-size: 0.8rem; padding: 6px 20px; min-height: 24px; }
  #input-area { background: #111; border-top: 1px solid #222; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-end; }
  #input-box { flex: 1; background: #1a1a1a; border: 1px solid #333; border-radius: 10px; color: #fff; font-family: 'JetBrains Mono', monospace; font-size: 0.92rem; padding: 10px 14px; resize: none; outline: none; max-height: 120px; }
  #input-box:focus { border-color: #00ff99; }
  .btn { border: none; border-radius: 8px; font-size: 1.1rem; padding: 10px 14px; cursor: pointer; font-weight: bold; transition: opacity 0.2s; }
  #send-btn { background: #00ff99; color: #0d0d0d; }
  #stop-btn { background: #ff4444; color: #fff; }
  .btn:disabled { opacity: 0.3; cursor: not-allowed; }
  #clear-btn { background: none; border: 1px solid #333; color: #555; font-size: 0.75rem; padding: 6px 12px; border-radius: 6px; cursor: pointer; margin: 0 16px 8px; font-family: 'JetBrains Mono', monospace; }
  #clear-btn:hover { border-color: #ff4444; color: #ff4444; }
  .dot-anim::after { content: ''; animation: dots 1.2s infinite; }
  @keyframes dots { 0%{content:'⠋'} 10%{content:'⠙'} 20%{content:'⠹'} 30%{content:'⠸'} 40%{content:'⠼'} 50%{content:'⠴'} 60%{content:'⠦'} 70%{content:'⠧'} 80%{content:'⠇'} 90%{content:'⠏'} }
</style>
</head>
<body>
<div id="header">
  <h1>⚡ Mini AI</h1>
  <span id="mem-count">🧠 0 msgs</span>
</div>
<div id="chat">
  <div class="msg system">Mini AI ready! Say something...</div>
</div>
<div id="status"></div>
<button id="clear-btn" onclick="clearMemory()">🗑 Clear Memory</button>
<div id="input-area">
  <textarea id="input-box" rows="1" placeholder="Type a message..." onkeydown="handleKey(event)" oninput="autoResize(this)"></textarea>
  <button class="btn" id="send-btn" onclick="sendMessage()">▶</button>
  <button class="btn" id="stop-btn" onclick="stopResponse()" disabled>■</button>
</div>

<script>
  let controller = null;
  let memCount = 0;

  function autoResize(el) {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 120) + 'px';
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  }

  function addMsg(text, cls) {
    const chat = document.getElementById('chat');
    const div = document.createElement('div');
    div.className = 'msg ' + cls;
    div.textContent = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
    return div;
  }

  function setStatus(text) { document.getElementById('status').textContent = text; }

  async function sendMessage() {
    const box = document.getElementById('input-box');
    const text = box.value.trim();
    if (!text) return;
    box.value = '';
    box.style.height = 'auto';

    addMsg(text, 'you');
    document.getElementById('send-btn').disabled = true;
    document.getElementById('stop-btn').disabled = false;
    setStatus('⠋  Thinking...');

    const thinkingDiv = addMsg('...', 'ai');
    controller = new AbortController();

    try {
      const res = await fetch('/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({message: text}),
        signal: controller.signal
      });
      const data = await res.json();
      thinkingDiv.textContent = data.reply;
      memCount = data.mem_count;
      document.getElementById('mem-count').textContent = '🧠 ' + memCount + ' msgs';
      setStatus('Ready');
    } catch(e) {
      if (e.name === 'AbortError') {
        thinkingDiv.textContent = '[Stopped]';
        thinkingDiv.style.color = '#555';
      } else {
        thinkingDiv.textContent = 'Error: ' + e.message;
      }
      setStatus('');
    }

    document.getElementById('send-btn').disabled = false;
    document.getElementById('stop-btn').disabled = true;
    controller = null;
  }

  function stopResponse() {
    if (controller) { controller.abort(); }
  }

  async function clearMemory() {
    await fetch('/clear', {method: 'POST'});
    memCount = 0;
    document.getElementById('mem-count').textContent = '🧠 0 msgs';
    addMsg('[Memory cleared]', 'system');
    setStatus('Memory cleared!');
  }
</script>
</body>
</html>
"""

memory = load_memory()

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/chat", methods=["POST"])
def chat():
    global memory
    data = request.get_json()
    user_input = data.get("message", "").strip()
    if not user_input:
        return jsonify({"reply": "Say something!", "mem_count": len(memory)})

    content = user_input
    if should_search(user_input):
        results = search(user_input)
        if results:
            content = f"{user_input}\n\n[Web search results:]\n{results}"

    memory.append({"role": "user", "content": content})
    if len(memory) > 30:
        memory = memory[-30:]

    full_messages = [{"role": "system", "content": SYSTEM}] + memory
    reply = ask_ai(full_messages)

    memory[-1]["content"] = user_input
    memory.append({"role": "assistant", "content": reply})
    save_memory(memory)

    return jsonify({"reply": reply, "mem_count": len(memory)})

@app.route("/clear", methods=["POST"])
def clear():
    global memory
    memory.clear()
    save_memory(memory)
    return jsonify({"status": "cleared"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

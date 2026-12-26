#!/usr/bin/env python3
"""
ORCA Nexus Event Streaming and Visualization Service (stdlib only)

Endpoints (single port 3100):
  GET /            → ORCA Nexus Pixel Office dashboard (HTML)
  GET /events      → Server-Sent Events stream (text/event-stream)
  GET /health      → JSON health/status
  GET /api/state   → current snapshot: agents, telemetry, recent events

No third-party dependencies. Read-only monitoring. No AI inference.
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

# Add ORCA engine to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
from runtime_collector import collect_events, HERMES_HOME

HOST = "127.0.0.1"
PORT = int(os.environ.get("ORCA_NEXUS_PORT", "3100"))
EVENT_RETENTION_MAX = int(os.environ.get("ORCA_EVENT_RETENTION_MAX", "5000"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("orca_nexus")

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
EVENT_BUFFER: list = []
CHAT_HISTORY: list = []      # dedicated chat transcript (not trimmed by telemetry volume)
CLIENT_QUEUES: set = set()   # asyncio.Queue per SSE client
ORCA_STATE_DB = Path(HERMES_HOME) / "orca" / "state.db"
REGISTRY_PATH = Path(HERMES_HOME) / "orca" / "registry" / "agents.json"


def snapshot() -> dict:
    """Build a JSON snapshot for /api/state."""
    agents = {}
    try:
        if REGISTRY_PATH.exists():
            reg = json.loads(REGISTRY_PATH.read_text())
            for k, v in reg.get("agents", {}).items():
                agents[k] = {
                    "id": k,
                    "acronym": v.get("acronym") or k.upper(),
                    "name": v.get("name", ""),
                    "status": v.get("status", "UNKNOWN"),
                    "phase": v.get("phase"),
                    "registry_id": v.get("registry_id"),
                    "agent_type": v.get("agent_type", "specialist"),
                }
    except Exception as e:
        logger.warning("registry read failed: %s", e)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "agents": agents,
        "event_count": len(EVENT_BUFFER),
        "recent_events": EVENT_BUFFER[-100:],
        "nexus_version": "1.0.0",
        "orca_version": "1.0.0",
        "read_only": True,
    }


# ---------------------------------------------------------------------------
# Event collection loop
# ---------------------------------------------------------------------------
async def collect_loop(interval: float = 1.5) -> None:
    logger.info("Event collection loop started (interval=%ss)", interval)
    while True:
        try:
            new_events = collect_events()
            if new_events:
                EVENT_BUFFER.extend(new_events)
                if len(EVENT_BUFFER) > EVENT_RETENTION_MAX:
                    del EVENT_BUFFER[: len(EVENT_BUFFER) - EVENT_RETENTION_MAX]
                # push to SSE clients
                for q in list(CLIENT_QUEUES):
                    for ev in new_events:
                        try:
                            q.put_nowait(ev)
                        except asyncio.QueueFull:
                            pass
                logger.info("collected %d events (buffer=%d)", len(new_events), len(EVENT_BUFFER))
            await asyncio.sleep(interval)
        except Exception as e:
            logger.error("collect error: %s", e)
            await asyncio.sleep(interval)


# ---------------------------------------------------------------------------
# HTTP server (asyncio, minimal parser)
# ---------------------------------------------------------------------------
async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        request_line = await reader.readline()
        if not request_line:
            writer.close()
            return
        parts = request_line.decode("latin-1").strip().split()
        method = parts[0] if len(parts) > 0 else "GET"
        path = parts[1] if len(parts) > 1 else "/"
        # drain headers
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b"\n", b""):
                break

        if path.startswith("/events"):
            await sse_stream(writer)
        elif method == "POST" and path.startswith("/api/chat"):
            body = await reader.read(65536)
            await handle_chat(writer, body)
        elif path.startswith("/api/state"):
            body = json.dumps(snapshot()).encode()
            await send(writer, 200, "application/json", body)
        elif path.startswith("/health"):
            body = json.dumps({
                "status": "healthy",
                "connected_sse_clients": len(CLIENT_QUEUES),
                "buffered_events": len(EVENT_BUFFER),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }).encode()
            await send(writer, 200, "application/json", body)
        else:
            dashboard_path = Path(__file__).resolve().parent / "dashboard.html"
            if dashboard_path.exists():
                await send(writer, 200, "text/html; charset=utf-8", dashboard_path.read_bytes())
            else:
                await send(writer, 200, "text/html; charset=utf-8", DASHBOARD_HTML.encode())
    except (ConnectionResetError, BrokenPipeError):
        pass
    except Exception as e:
        logger.warning("http handler error: %s", e)
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle_chat(writer, body: bytes) -> None:
    """POST /api/chat — receive a chat command from the dashboard, echo it
    back to the sender and broadcast it as a chat_command event to all
    connected monitoring clients (SSE). Read-only w.r.t. Hermes core: chat
    commands are recorded as ORCA Nexus events in the event buffer only."""
    try:
        data = json.loads(body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        await send(writer, 400, "application/json", b'{"error":"invalid_json"}')
        return
    text = str(data.get("text", "")).strip()
    agent_id = str(data.get("agent_id") or "orca").strip()
    if not text:
        await send(writer, 400, "application/json", b'{"error":"empty_message"}')
        return
    if len(text) > 4000:
        text = text[:4000]

    import re
    from urllib.parse import quote
    # secret redaction: never accept anything that looks like a key
    REDACT_RE = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|api[_-]?key\s*[:=]\s*\S+|Bearer\s+\S+)", re.I)
    redacted = REDACT_RE.sub("[REDACTED]", text)

    ev = {
        "event_id": f"chat-{uuid4().hex}",
        "schema_version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": "chat_command",
        "agent_id": agent_id,
        "agent_instance_id": None,
        "session_id": "orca-nexus-dashboard",
        "task_id": None,
        "tool_name": None,
        "model": None,
        "provider": None,
        "input_tokens": None,
        "output_tokens": None,
        "latency_ms": None,
        "error_code": None,
        "artifact_reference": None,
        "sanitized_message": redacted,
        "telemetry_source": "orca_nexus_chat",
    }
    EVENT_BUFFER.append(ev)
    if len(EVENT_BUFFER) > EVENT_RETENTION_MAX:
        del EVENT_BUFFER[: len(EVENT_BUFFER) - EVENT_RETENTION_MAX]
    CHAT_HISTORY.append(ev)
    for q in list(CLIENT_QUEUES):
        try:
            q.put_nowait(ev)
        except asyncio.QueueFull:
            pass
    await send(writer, 200, "application/json", json.dumps({
        "ok": True, "event_id": ev["event_id"], "agent_id": agent_id,
        "echo": redacted,
    }).encode())


async def send(writer, status: int, ctype: str, body: bytes) -> None:
    status_text = {200: "OK", 404: "Not Found", 500: "Internal Server Error"}.get(status, "OK")
    head = (
        f"HTTP/1.1 {status} {status_text}\r\n"
        f"Content-Type: {ctype}\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
        "Access-Control-Allow-Headers: Content-Type\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Cache-Control: no-store\r\n"
        f"Connection: close\r\n\r\n"
    ).encode()
    writer.write(head + body)
    await writer.drain()


async def sse_stream(writer) -> None:
    head = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/event-stream\r\n"
        "Cache-Control: no-cache\r\n"
        "Connection: keep-alive\r\n"
        "Access-Control-Allow-Origin: *\r\n\r\n"
    ).encode()
    writer.write(head)
    await writer.drain()

    q: asyncio.Queue = asyncio.Queue(maxsize=2000)
    CLIENT_QUEUES.add(q)
    try:
        # Replay recent events first
        for ev in EVENT_BUFFER[-100:]:
            if ev.get("telemetry_source") == "orca_nexus_chat":
                continue  # replayed from CHAT_HISTORY below
            writer.write(f"data: {json.dumps(ev)}\n\n".encode())
        for ev in CHAT_HISTORY[-100:]:
            writer.write(f"data: {json.dumps(ev)}\n\n".encode())
        await writer.drain()
        while True:
            try:
                ev = await asyncio.wait_for(q.get(), timeout=15)
                writer.write(f"data: {json.dumps(ev)}\n\n".encode())
                await writer.drain()
            except asyncio.TimeoutError:
                writer.write(b": keepalive\n\n")
                await writer.drain()
    except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError):
        pass
    finally:
        CLIENT_QUEUES.discard(q)


# ---------------------------------------------------------------------------
# Dashboard HTML
# ---------------------------------------------------------------------------
DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ORCA Nexus — Pixel Office</title>
<style>
  :root { --fg:#e6e6e6; --muted:#7a7a7a; --accent:#00d4aa; --border:#2a2a2a; --card:#141414; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { font-family: ui-monospace, Menlo, monospace; background:#0b0b0b; color:var(--fg); }
  header { display:flex; justify-content:space-between; align-items:center; padding:.7rem 1rem;
           background:#111; border-bottom:1px solid var(--border); }
  h1 { font-size:.95rem; font-weight:600; letter-spacing:.04em; }
  .dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:#ff5f57; margin-right:.4rem; }
  .dot.on { background:#4cd137; }
  main { display:grid; grid-template-columns:2fr 1fr; gap:.6rem; padding:.6rem; }
  .panel { background:var(--card); border:1px solid var(--border); border-radius:6px; padding:.6rem; }
  .panel h2 { font-size:.7rem; color:var(--muted); font-weight:600; text-transform:uppercase;
              letter-spacing:.08em; margin-bottom:.4rem; }
  #office { position:relative; height:340px; background:#0f1419; border-radius:4px; overflow:hidden; }
  .agent { position:absolute; width:18px; height:18px; border-radius:3px; transition:left .5s ease, top .5s ease, background .3s; }
  .agent::after { content:attr(data-acronym); position:absolute; top:20px; left:-6px; font-size:6px; color:#5a5a5a; white-space:nowrap; }
  .status-ACTIVE { background:#4cd137; box-shadow:0 0 10px #4cd13766; }
  .status-REGISTERED { background:#0a84ff; }
  .status-PLANNED { background:#3a3a3a; }
  .status-DISABLED { background:#5a1a1a; }
  #agents { max-height:150px; overflow:auto; font-size:.65rem; color:var(--muted); }
  #log { height:200px; overflow:auto; font-size:.62rem; line-height:1.5; color:#8a8a8a;
         background:#060606; border-radius:4px; padding:.4rem; }
  .ev { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .ev b { color:var(--accent); font-weight:500; }
  .stats { display:grid; grid-template-columns:repeat(4,1fr); gap:.4rem; margin-bottom:.5rem; }
  .stat { background:#0d0d0d; border:1px solid var(--border); border-radius:4px; padding:.4rem; text-align:center; }
  .stat .n { font-size:1rem; color:var(--accent); }
  .stat .l { font-size:.55rem; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
</style>
</head>
<body>
<header>
  <h1>ORCA NEXUS — PIXEL OFFICE</h1>
  <div><span class="dot" id="dot"></span><span id="conn">connecting…</span></div>
</header>
<main>
  <div>
    <div class="stats">
      <div class="stat"><div class="n" id="s-agents">0</div><div class="l">Agents</div></div>
      <div class="stat"><div class="n" id="s-active">0</div><div class="l">Active</div></div>
      <div class="stat"><div class="n" id="s-events">0</div><div class="l">Events</div></div>
      <div class="stat"><div class="n" id="s-tokens">0</div><div class="l">Tokens</div></div>
    </div>
    <div class="panel">
      <h2>Pixel Office — Live Agent Floor</h2>
      <div id="office"></div>
    </div>
    <div class="panel" style="margin-top:.6rem">
      <h2>Event Stream</h2>
      <div id="log"></div>
    </div>
  </div>
  <div>
    <div class="panel">
      <h2>Registry</h2>
      <div id="agents"></div>
    </div>
  </div>
</main>
<script>
let agents = {}, eventCount = 0, tokenTotal = 0;
const office = document.getElementById('office');
const log = document.getElementById('log');

function placeAgents() {
  const w = office.clientWidth, h = office.clientHeight;
  const keys = Object.keys(agents);
  keys.forEach((k, i) => {
    const a = agents[k];
    if (!a.el) {
      a.el = document.createElement('div');
      a.el.className = 'agent status-' + a.status;
      a.el.dataset.acronym = a.acronym;
      a.el.title = a.name + ' (' + a.status + ')';
      office.appendChild(a.el);
    }
    // deterministic layout in a grid
    const cols = 6;
    a.x = 20 + (i % cols) * ((w - 60) / cols);
    a.y = 30 + Math.floor(i / cols) * ((h - 60) / Math.max(1, Math.ceil(keys.length / cols)));
    a.el.style.left = a.x + 'px';
    a.el.style.top = a.y + 'px';
    a.el.className = 'agent status-' + a.status;
  });
}

async function loadState() {
  const r = await fetch('/api/state');
  const s = await r.json();
  agents = {};
  for (const [k, v] of Object.entries(s.agents)) agents[k] = {...v};
  placeAgents();
  document.getElementById('s-agents').textContent = Object.keys(agents).length;
  document.getElementById('s-active').textContent =
    Object.values(agents).filter(a => a.status === 'ACTIVE').length;
  document.getElementById('s-events').textContent = s.event_count;
  document.getElementById('agents').innerHTML = Object.values(agents)
    .filter(a => a.status === 'ACTIVE' || a.status === 'REGISTERED')
    .map(a => `<div>${a.acronym} — ${a.status} — ${a.agent_type}</div>`).join('');
}

function addEvent(ev) {
  eventCount++;
  tokenTotal += (ev.input_tokens || 0) + (ev.output_tokens || 0);
  document.getElementById('s-events').textContent = eventCount;
  document.getElementById('s-tokens').textContent = tokenTotal.toLocaleString();

  const d = new Date(ev.timestamp);
  const t = isNaN(d) ? '' : d.toLocaleTimeString();
  const row = document.createElement('div');
  row.className = 'ev';
  row.innerHTML = `<b>${ev.event_type || '?'}</b> ${ev.agent_id || ev.model || ''} · ${ev.telemetry_source || ''} · ${t}`;
  log.appendChild(row);
  while (log.childElementCount > 200) log.removeChild(log.firstChild);
  log.scrollTop = log.scrollHeight;

  // flash agent if identified
  if (ev.agent_id && agents[ev.agent_id] && agents[ev.agent_id].el) {
    const el = agents[ev.agent_id].el;
    el.style.transform = 'scale(1.5)';
    setTimeout(() => el.style.transform = '', 400);
  }
}

function connect() {
  const es = new EventSource('/events');
  es.onopen = () => {
    document.getElementById('dot').classList.add('on');
    document.getElementById('conn').textContent = 'live';
  };
  es.onerror = () => {
    document.getElementById('dot').classList.remove('on');
    document.getElementById('conn').textContent = 'reconnecting…';
  };
  es.onmessage = (e) => {
    try { addEvent(JSON.parse(e.data)); } catch(_) {}
  };
}

loadState().then(() => setInterval(loadState, 30000));
connect();
</script>
</body>
</html>
"""


async def main() -> None:
    server = await asyncio.start_server(handle_client, HOST, PORT)
    logger.info("ORCA Nexus listening on http://%s:%s", HOST, PORT)
    logger.info("  Dashboard: http://%s:%s/", HOST, PORT)
    logger.info("  SSE stream: http://%s:%s/events", HOST, PORT)
    logger.info("  Health: http://%s:%s/health", HOST, PORT)
    logger.info("Read-only monitoring. No AI inference.")
    asyncio.create_task(collect_loop())
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("server stopped")

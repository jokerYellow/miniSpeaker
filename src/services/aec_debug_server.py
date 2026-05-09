"""Local HTTP server for AEC debug monitoring."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import queue
import threading
from urllib.parse import unquote, urlparse

from services.aec_debug_collector import AECDebugCollector
from services.realtime_session_controller import RealtimeSessionController


HTML_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AEC Debug Monitor</title>
  <style>
    :root { --bg:#f4efe5; --card:#fffaf2; --ink:#18212b; --muted:#6c7480; --bad:#a63d40; --warn:#d17b0f; --line:#dfd3bf; }
    body { margin:0; font-family: "SF Mono", "IBM Plex Sans", sans-serif; background:linear-gradient(180deg,#efe5d5 0%,#f7f2ea 100%); color:var(--ink); }
    main { max-width: 1120px; margin: 0 auto; padding: 24px; }
    h1 { font-size: 28px; margin:0 0 8px; }
    p { color:var(--muted); margin:0 0 16px; }
    .toolbar { display:flex; gap:12px; align-items:center; margin-bottom:20px; flex-wrap:wrap; }
    .pill { border:1px solid var(--line); border-radius:999px; padding:8px 12px; background:#fff; font-size:13px; }
    .grid { display:grid; gap:16px; }
    .card { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:16px; box-shadow:0 10px 20px rgba(0,0,0,0.04); }
    .card.alert { border-color: rgba(166,61,64,0.45); box-shadow:0 12px 24px rgba(166,61,64,0.08); }
    .head { display:flex; justify-content:space-between; gap:16px; margin-bottom:12px; flex-wrap:wrap; }
    .meta { display:grid; grid-template-columns: repeat(auto-fit,minmax(160px,1fr)); gap:10px; margin-bottom:12px; }
    .metric { background:#fff; border-radius:12px; padding:10px; border:1px solid rgba(223,211,191,0.8); }
    .metric strong { display:block; font-size:12px; color:var(--muted); margin-bottom:4px; }
    .audio-row { display:grid; grid-template-columns: repeat(auto-fit,minmax(280px,1fr)); gap:12px; }
    audio { width:100%; }
    .empty { padding:32px; text-align:center; border:1px dashed var(--line); border-radius:16px; color:var(--muted); background:rgba(255,255,255,0.55); }
    #live-section { margin-bottom:24px; }
    #waveform-canvas { display:block; width:100%; height:120px; border-radius:10px; background:#0f172a; }
    .vad-badge { border-radius:999px; padding:4px 14px; font-size:12px; font-weight:700; color:#fff; transition:background 0.3s; }
    .vad-timeline { display:flex; height:14px; border-radius:6px; overflow:hidden; margin-top:8px; gap:2px; }
    .timeline-seg { flex:1; border-radius:2px; }
    .live-dot { width:8px; height:8px; border-radius:50%; background:#22c55e; display:inline-block; margin-right:6px; animation:livepulse 1.2s ease-in-out infinite; }
    .live-dot.off { background:#6b7280; animation:none; }
    @keyframes livepulse { 0%,100%{opacity:1} 50%{opacity:0.2} }
    #conv-panel { margin-top:14px; max-height:320px; overflow-y:auto; display:flex; flex-direction:column; gap:4px; padding-right:4px; scroll-behavior:smooth; }
    .msg-row { display:flex; gap:6px; align-items:baseline; font-size:13px; line-height:1.5; }
    .msg-label { flex-shrink:0; font-size:11px; color:var(--muted); width:72px; text-align:right; }
    .msg-text { word-break:break-word; }
    .msg-time { font-size:10px; color:var(--muted); flex-shrink:0; }
  </style>
</head>
<body>
  <main>
    <h1>AEC Debug Monitor</h1>
    <p>结束实时对话后，再拼接整段会话的 AEC 前后音频和统计信息。</p>
    <div class="toolbar">
      <div class="pill" id="status">连接中</div>
      <div class="pill" id="updated">最近刷新: --</div>
      <div class="pill" id="count">音频状态: 0</div>
    </div>
    <div class="toolbar">
      <div class="pill" id="session">会话状态: --</div>
      <button id="start-btn" class="pill" type="button">开启实时对话</button>
      <button id="stop-btn" class="pill" type="button">结束实时对话</button>
    </div>
    <section class="card" id="live-section">
      <div class="head">
        <div><span class="live-dot off" id="live-dot"></span><strong>实时音频监控</strong></div>
        <span class="vad-badge" id="vad-badge" style="background:#6b7280">等待中</span>
      </div>
      <canvas id="waveform-canvas"></canvas>
      <div id="vad-timeline" class="vad-timeline"></div>
      <div class="meta" id="live-metrics" style="margin-top:10px"></div>
      <div id="conv-panel"></div>
    </section>
    <section id="windows" class="grid">
      <div class="empty">等待整段音频数据...</div>
    </section>
  </main>
  <script>
    const windowsEl = document.getElementById('windows');
    const statusEl = document.getElementById('status');
    const updatedEl = document.getElementById('updated');
    const countEl = document.getElementById('count');
    const sessionEl = document.getElementById('session');
    const startBtn = document.getElementById('start-btn');
    const stopBtn = document.getElementById('stop-btn');

    function metric(label, value) {
      return `<div class="metric"><strong>${label}</strong><span>${value}</span></div>`;
    }

    function renderRecording(item) {
      const suspicious = item.reference_active && (
        item.local_vad_detected ||
        (item.aec_ratio_rms !== null && item.aec_ratio_rms >= 0.85) ||
        (item.processed_samples > 0 && item.voice_frames > 0)
      );
      return `
        <article class="card ${suspicious ? 'alert' : ''}">
          <div class="head">
            <div>
              <strong>整段会话音频</strong>
              <div>开始: ${item.captured_at_start}</div>
            </div>
            <div>${suspicious ? '可疑音频' : '正常音频'}</div>
          </div>
          <div class="meta">
            ${metric('updated_at', item.updated_at)}
            ${metric('window_count', item.window_count)}
            ${metric('reference_active', item.reference_active)}
            ${metric('reference_age_ms', item.reference_age_ms)}
            ${metric('voice_frames', `${item.voice_frames}/${item.frames}`)}
            ${metric('min_voice_frames', item.min_voice_frames)}
            ${metric('raw_rms / processed_rms', `${item.raw_rms} / ${item.processed_rms}`)}
            ${metric('reference_rms', item.reference_rms ?? 0)}
            ${metric('raw_peak / processed_peak', `${item.raw_peak} / ${item.processed_peak}`)}
            ${metric('reference_peak', item.reference_peak ?? 0)}
            ${metric('aec_delta_rms', item.aec_delta_rms)}
            ${metric('aec_ratio_rms', item.aec_ratio_rms ?? 'null')}
            ${metric('raw / processed / reference samples', `${item.raw_samples} / ${item.processed_samples} / ${item.reference_samples ?? 0}`)}
            ${metric('aec_warmup_active', item.aec_warmup_active ?? false)}
            ${metric('playback_buffer_ms', item.playback_buffer_ms ?? 0)}
            ${metric('reverse_frames_queued', item.reverse_frames_queued ?? 0)}
            ${metric('duration_ms', item.duration_ms)}
            ${metric('local_vad_detected', item.local_vad_detected)}
          </div>
          <div class="audio-row">
            <div>
              <strong>AEC 前音频</strong>
              <audio controls preload="none" src="/audio/${item.raw_file}?ts=${encodeURIComponent(item.updated_at)}"></audio>
            </div>
            <div>
              <strong>AEC 后音频</strong>
              <audio controls preload="none" src="/audio/${item.processed_file}?ts=${encodeURIComponent(item.updated_at)}"></audio>
            </div>
            <div>
              <strong>参考音频</strong>
              <audio controls preload="none" src="/audio/${item.reference_file}?ts=${encodeURIComponent(item.updated_at)}"></audio>
            </div>
          </div>
        </article>`;
    }

    function applySessionStatus(status) {
      sessionEl.textContent = `会话状态: ${status.state}`;
      startBtn.disabled = status.active === true;
      stopBtn.disabled = status.active !== true;
    }

    async function postSessionAction(action) {
      const response = await fetch(`/api/session/${action}`, { method: 'POST' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const payload = await response.json();
      applySessionStatus(payload.session);
      return payload.session;
    }

    async function waitForIdleAfterStop() {
      while (true) {
        const response = await fetch('/api/windows', { cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (payload.session) {
          applySessionStatus(payload.session);
          if (payload.session.active !== true) {
            return payload;
          }
        }
        await new Promise((resolve) => window.setTimeout(resolve, 300));
      }
    }

    async function refresh() {
      try {
        const response = await fetch('/api/windows', { cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        const recording = payload.recording || null;
        if (payload.session) {
          applySessionStatus(payload.session);
        }
        countEl.textContent = recording ? '音频状态: 已采集' : '音频状态: 暂无';
        updatedEl.textContent = `最近刷新: ${new Date().toLocaleTimeString()}`;
        statusEl.textContent = '已连接';
        windowsEl.innerHTML = recording
          ? renderRecording(recording)
          : '<div class="empty">暂无整段音频数据</div>';
      } catch (error) {
        statusEl.textContent = `刷新失败: ${error.message}`;
      }
    }

    startBtn.addEventListener('click', async () => {
      try {
        await postSessionAction('start');
        windowsEl.innerHTML = '<div class="empty">实时对话进行中，结束后会在这里生成整段音频。</div>';
        countEl.textContent = '音频状态: 采集中';
        updatedEl.textContent = '最近刷新: 等待结束';
        statusEl.textContent = '会话已启动';
      } catch (error) {
        statusEl.textContent = `启动失败: ${error.message}`;
      }
    });
    stopBtn.addEventListener('click', async () => {
      try {
        statusEl.textContent = '正在结束会话并拼接音频...';
        await postSessionAction('stop');
        const payload = await waitForIdleAfterStop();
        const recording = payload.recording || null;
        countEl.textContent = recording ? '音频状态: 已采集' : '音频状态: 暂无';
        updatedEl.textContent = `最近刷新: ${new Date().toLocaleTimeString()}`;
        statusEl.textContent = '会话已结束';
        windowsEl.innerHTML = recording
          ? renderRecording(recording)
          : '<div class="empty">本次会话没有生成整段音频</div>';
      } catch (error) {
        statusEl.textContent = `停止失败: ${error.message}`;
      }
    });

    refresh();

    // ---- Live Monitor ----
    const VISIBLE_WINDOWS = 15;
    const VAD_COLORS = { voice: '#22c55e', reference: '#ef4444', silence: '#64748b' };
    const VAD_LABELS = { voice: '检测到声音', reference: 'TTS 播放中', silence: '静音' };

    function computeVadState(vad) {
      if (vad.reference_active) return 'reference';
      if (vad.raw_rms > 300) return 'voice';
      return 'silence';
    }

    function decodeInt16PCM(b64) {
      if (!b64) return new Int16Array(0);
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return new Int16Array(bytes.buffer);
    }

    const windowRing = [];
    let partialRow = null;

    function convPanel() { return document.getElementById('conv-panel'); }

    function appendRow(label, text, time) {
      const panel = convPanel();
      const row = document.createElement('div');
      row.className = 'msg-row';
      row.innerHTML = `<span class="msg-label">${label}</span><span class="msg-text">${text}</span><span class="msg-time">${time || new Date().toLocaleTimeString()}</span>`;
      panel.appendChild(row);
      panel.scrollTop = panel.scrollHeight;
      return row;
    }

    function resizeCanvas() {
      const c = document.getElementById('waveform-canvas');
      c.width = c.offsetWidth || 900;
      c.height = 120;
    }
    window.addEventListener('resize', () => { resizeCanvas(); requestAnimationFrame(drawWaveform); });
    resizeCanvas();

    function drawWaveform() {
      const canvas = document.getElementById('waveform-canvas');
      const ctx = canvas.getContext('2d');
      const W = canvas.width, H = canvas.height, midY = H / 2;
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = 'rgba(255,255,255,0.08)';
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, midY); ctx.lineTo(W, midY); ctx.stroke();
      if (windowRing.length === 0) return;
      const windowWidth = W / VISIBLE_WINDOWS;
      windowRing.forEach((win, i) => {
        const slotIndex = VISIBLE_WINDOWS - windowRing.length + i;
        const xStart = slotIndex * windowWidth;
        const pcm = win.pcm;
        if (pcm.length === 0) return;
        const samplesPerPixel = pcm.length / windowWidth;
        ctx.strokeStyle = VAD_COLORS[win.vadState];
        ctx.lineWidth = 1;
        ctx.beginPath();
        for (let px = 0; px < windowWidth; px++) {
          const s0 = Math.floor(px * samplesPerPixel);
          const s1 = Math.min(Math.ceil((px + 1) * samplesPerPixel), pcm.length);
          let peak = 0;
          for (let s = s0; s < s1; s++) { const abs = Math.abs(pcm[s]); if (abs > peak) peak = abs; }
          const h = (peak / 32768) * midY * 0.9;
          const x = Math.floor(xStart + px) + 0.5;
          ctx.moveTo(x, midY - h); ctx.lineTo(x, midY + h);
        }
        ctx.stroke();
        if (slotIndex > 0) {
          ctx.strokeStyle = 'rgba(255,255,255,0.06)';
          ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(xStart, 0); ctx.lineTo(xStart, H); ctx.stroke();
        }
      });
      if (windowRing.length > 0) {
        const rms = windowRing[windowRing.length - 1].vad.raw_rms;
        const rmsH = (rms / 32768) * midY * 0.9;
        ctx.strokeStyle = 'rgba(255,255,255,0.35)';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(W - 16, midY - rmsH); ctx.lineTo(W, midY - rmsH); ctx.stroke();
      }
    }

    function updateVadBadge(vad, vadState) {
      const badge = document.getElementById('vad-badge');
      badge.textContent = VAD_LABELS[vadState];
      badge.style.background = VAD_COLORS[vadState];
    }

    function updateLiveMetrics(vad) {
      const el = document.getElementById('live-metrics');
      el.innerHTML = [
        metric('raw_rms', vad.raw_rms.toFixed(0)),
        metric('processed_rms', vad.processed_rms.toFixed(0)),
        metric('voice_frames', `${vad.voice_frames}/${vad.frames}`),
        metric('emitted_samples', vad.emitted_samples),
        metric('aec_warmup', vad.aec_warmup_active ? '是' : '否'),
        metric('reference_active', vad.reference_active ? '是' : '否'),
      ].join('');
    }

    function updateTimeline() {
      const el = document.getElementById('vad-timeline');
      el.innerHTML = windowRing.map(win => {
        const tip = `#${win.idx}: rms=${win.vad.raw_rms.toFixed(0)} voice=${win.vad.voice_frames}/${win.vad.frames}`;
        return `<div class="timeline-seg" style="background:${VAD_COLORS[win.vadState]}" title="${tip}"></div>`;
      }).join('');
    }

    let sseConn = null;
    function connectLive() {
      if (sseConn) sseConn.close();
      sseConn = new EventSource('/api/live');
      sseConn.onopen = () => { document.getElementById('live-dot').classList.remove('off'); };
      sseConn.onmessage = (evt) => {
        const data = JSON.parse(evt.data);
        if (data.type === 'transcript') {
          const LABELS = {
            partial:          '识别中',
            final_transcript: 'STT 原文',
            filtered:         '已过滤',
            user:             '用户',
            assistant:        '助手',
          };
          const label = LABELS[data.event_type] || data.event_type;
          if (data.event_type === 'partial') {
            if (!partialRow) {
              partialRow = appendRow(label, data.text, data.timestamp);
            } else {
              partialRow.querySelector('.msg-text').textContent = data.text;
              partialRow.querySelector('.msg-time').textContent = data.timestamp || new Date().toLocaleTimeString();
              convPanel().scrollTop = convPanel().scrollHeight;
            }
          } else {
            if (data.event_type !== 'assistant') partialRow = null;
            appendRow(label, data.text, data.timestamp);
          }
          return;
        }
        if (data.type !== 'window') return;
        const pcm = decodeInt16PCM(data.raw_pcm_b64);
        const vadState = computeVadState(data.vad);
        windowRing.push({ pcm, vad: data.vad, vadState, idx: data.window_index });
        if (windowRing.length > VISIBLE_WINDOWS) windowRing.shift();
        updateVadBadge(data.vad, vadState);
        updateLiveMetrics(data.vad);
        updateTimeline();
        requestAnimationFrame(drawWaveform);
      };
      sseConn.onerror = () => {
        document.getElementById('live-dot').classList.add('off');
        document.getElementById('vad-badge').style.background = '#6b7280';
      };
    }
    connectLive();
  </script>
</body>
</html>
"""


class AECDebugServer:
    """Serve local HTML/JSON/audio views for AEC debug windows."""

    def __init__(
        self,
        *,
        collector: AECDebugCollector,
        controller: RealtimeSessionController | None = None,
        host: str = "127.0.0.1",
        port: int = 7072,
    ):
        self.collector = collector
        self.controller = controller
        self.host = host
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        handler = self._make_handler()
        self._httpd = ThreadingHTTPServer((self.host, self.port), handler)
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="AECDebugServer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self.collector.close_all_live_subscribers()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._thread = None

    def _make_handler(self):
        collector = self.collector
        controller = self.controller

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path == "/":
                    self._send_html(HTML_PAGE)
                    return
                if parsed.path == "/api/windows":
                    payload = {"recording": collector.get_recording()}
                    if controller is not None:
                        payload["session"] = controller.get_status()
                    self._send_json(payload)
                    return
                if parsed.path.startswith("/audio/"):
                    filename = unquote(parsed.path.removeprefix("/audio/"))
                    path = collector.get_audio_path(filename)
                    if path is None:
                        self.send_error(404, "Audio file not found")
                        return
                    self._send_file(path)
                    return
                if parsed.path == "/api/live":
                    self._stream_sse()
                    return
                self.send_error(404, "Not found")

            def do_POST(self):
                parsed = urlparse(self.path)
                if controller is None:
                    self.send_error(503, "Session controller unavailable")
                    return
                if parsed.path == "/api/session/start":
                    controller.start_session()
                    self._send_json({"session": controller.get_status()})
                    return
                if parsed.path == "/api/session/stop":
                    controller.stop_session()
                    self._send_json({"session": controller.get_status()})
                    return
                self.send_error(404, "Not found")

            def log_message(self, format, *args):  # noqa: A003
                return

            def _stream_sse(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                q = collector.add_live_subscriber()
                try:
                    while True:
                        try:
                            event = q.get(timeout=15)
                        except queue.Empty:
                            self.wfile.write(b": heartbeat\n\n")
                            self.wfile.flush()
                            continue
                        if event is None:
                            break
                        self.wfile.write(
                            f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
                        )
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    collector.remove_live_subscriber(q)

            def _send_json(self, payload):
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _send_html(self, html):
                data = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _send_file(self, path: Path):
                data = path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        return Handler

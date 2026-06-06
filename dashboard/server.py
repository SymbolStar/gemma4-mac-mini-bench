#!/usr/bin/env python3
"""Gemma4 bench live dashboard. Serves HTML + JSON snapshot of:
 - ollama loaded models / VRAM / TTL
 - llama-server processes (CPU/RSS/uptime)
 - bench.py process state
 - any results.json/progress.log that bench writes
"""
import json, subprocess, time, urllib.request, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = 8766
BENCH_DIR = Path("/Volumes/DevDisk/kb/projects/gemma4-bench")
OLLAMA = "http://127.0.0.1:11434"

INDEX_HTML = open(Path(__file__).parent / "index.html").read() if (Path(__file__).parent / "index.html").exists() else "<h1>missing index.html</h1>"

def sh(cmd):
    try:
        return subprocess.check_output(cmd, text=True, timeout=3).strip()
    except Exception as e:
        return ""

def fetch_ollama_ps():
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/ps", timeout=2) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"models": [], "error": str(e)}

def list_llama_procs():
    """Return list of {pid, pcpu, rss_gb, etime, model_blob}."""
    out = sh(["ps", "-axo", "pid,pcpu,rss,etime,command"])
    rows = []
    for line in out.splitlines()[1:]:
        if "llama-server" not in line:
            continue
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        pid, pcpu, rss, etime, cmd = parts
        # extract --model path tail (sha256-xxxx)
        blob = ""
        if "--model" in cmd:
            try:
                blob_path = cmd.split("--model", 1)[1].split()[0]
                blob = os.path.basename(blob_path)
            except Exception:
                pass
        try:
            rows.append({
                "pid": int(pid),
                "pcpu": float(pcpu),
                "rss_gb": int(rss) / 1024 / 1024,
                "etime": etime,
                "blob": blob,
            })
        except Exception:
            pass
    return rows

def bench_state():
    """Find bench.py-like processes and any output files."""
    out = sh(["ps", "-axo", "pid,pcpu,rss,etime,command"])
    procs = []
    for line in out.splitlines()[1:]:
        if "bench.py" not in line:
            continue
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        try:
            procs.append({
                "pid": int(parts[0]),
                "pcpu": float(parts[1]),
                "rss_mb": int(parts[2]) / 1024,
                "etime": parts[3],
                "command": parts[4],
            })
        except Exception:
            pass
    files = {}
    for name in ("results.json", "progress.log", "bench.log"):
        f = BENCH_DIR / name
        if f.exists():
            try:
                files[name] = {
                    "size": f.stat().st_size,
                    "mtime": f.stat().st_mtime,
                    "tail": open(f, errors="replace").read()[-2000:],
                }
            except Exception as e:
                files[name] = {"error": str(e)}
    return {"procs": procs, "files": files}

def snapshot():
    return {
        "ts": time.time(),
        "ollama": fetch_ollama_ps(),
        "llama_procs": list_llama_procs(),
        "bench": bench_state(),
    }

class H(BaseHTTPRequestHandler):
    def log_message(self, *a, **k): pass  # silence
    def do_POST(self):
        if self.path == "/api/chat" or self.path == "/api/chat_ctx":
            length = int(self.headers.get('Content-Length') or 0)
            try:
                body = json.loads(self.rfile.read(length))
            except Exception:
                self.send_error(400); return
            model = body.get('model') or 'gemma4-e4b-q4'
            think = bool(body.get('think', False))
            if self.path == "/api/chat_ctx":
                endpoint = f"{OLLAMA}/api/chat"
                messages = body.get('messages') or []
                payload = {
                    'model': model,
                    'messages': messages,
                    'stream': True,
                    'think': think,
                }
            else:
                endpoint = f"{OLLAMA}/api/generate"
                prompt = body.get('prompt') or ''
                payload = {
                    'model': model,
                    'prompt': prompt,
                    'stream': True,
                    'think': think,
                }
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Accel-Buffering', 'no')
            self.end_headers()
            try:
                req = urllib.request.Request(
                    endpoint,
                    data=json.dumps(payload).encode(),
                    headers={'Content-Type': 'application/json'},
                )
                with urllib.request.urlopen(req, timeout=600) as r:
                    for raw in r:
                        if not raw: continue
                        try:
                            obj = json.loads(raw)
                        except Exception:
                            continue
                        frame = json.dumps(obj, ensure_ascii=False)
                        try:
                            self.wfile.write(f"data: {frame}\n\n".encode('utf-8'))
                            self.wfile.flush()
                        except (BrokenPipeError, ConnectionResetError):
                            return
                        if obj.get('done'):
                            return
            except Exception as e:
                err = json.dumps({'error': str(e)})
                try:
                    self.wfile.write(f"data: {err}\n\n".encode('utf-8'))
                except Exception:
                    pass
            return
        self.send_error(404)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            html = open(Path(__file__).parent / "index.html").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
            return
        if self.path == "/api/snapshot":
            data = json.dumps(snapshot(), ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404)

if __name__ == "__main__":
    print(f"🦙 gemma4 bench dashboard → http://127.0.0.1:{PORT}/")
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()

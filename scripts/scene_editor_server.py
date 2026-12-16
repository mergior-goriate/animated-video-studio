#!/usr/bin/env python3
"""Local API for the Animated Video Studio 3D scene editor."""
from __future__ import annotations
import argparse, base64, json, os, re, subprocess, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = (ROOT / "projects" / "scene-editor").resolve()
MAX_BODY = 180 * 1024 * 1024

def safe_name(value):
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", str(value or "scene")).strip("-")[:64]
    return name or "scene"

class Handler(BaseHTTPRequestHandler):
    def _send(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path not in ("/", "/index.html", "/health"):
            return self._send(404, {"error":"Recurso não encontrado."})
        if self.path == "/health":
            return self._send(200, {"status":"ok","service":"avs-scene-editor"})
        page = ROOT / "templates" / "scene-editor.html"
        if not page.is_file(): return self._send(500, {"error":"Interface do editor não encontrada."})
        body = page.read_bytes()
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers(); self.wfile.write(body)
    def do_OPTIONS(self):
        self.send_response(204); self.send_header("Access-Control-Allow-Origin", "http://127.0.0.1")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS"); self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.end_headers()
    def do_POST(self):
        if self.path not in ("/api/save", "/api/export-blend"):
            return self._send(404, {"error":"Endpoint não encontrado."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY: return self._send(413, {"error":"Pedido vazio ou demasiado grande."})
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
                return self._send(400, {"error":"Versão ou estrutura do projecto inválida."})
            PROJECTS.mkdir(parents=True, exist_ok=True)
            name = safe_name(payload.get("name"))
            glb64 = payload.pop("glb_base64", "")
            if self.path == "/api/save":
                if not glb64: return self._send(400, {"error":"O editor não enviou a geometria GLB do projecto."})
                try: glb = base64.b64decode(glb64, validate=True)
                except Exception: return self._send(400, {"error":"GLB em base64 inválido."})
                if not glb.startswith(b"glTF"): return self._send(400, {"error":"O ficheiro recebido não é um GLB válido."})
                model = PROJECTS / (name + ".glb")
                target = PROJECTS / (name + ".scene.json")
                model.write_bytes(glb)
                payload["model_file"] = model.name
                target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                return self._send(200, {"file":str(target.relative_to(ROOT)), "model":str(model.relative_to(ROOT)), "objects":len(payload.get("objects", []))})
            blender = os.environ.get("BLENDER_BIN", "blender")
            if not glb64: return self._send(400, {"error":"O editor não enviou o GLB da cena."})
            try: glb = base64.b64decode(glb64, validate=True)
            except Exception: return self._send(400, {"error":"GLB em base64 inválido."})
            if not glb.startswith(b"glTF"): return self._send(400, {"error":"O ficheiro recebido não é um GLB válido."})
            with tempfile.TemporaryDirectory(prefix="avs-scene-") as tmp:
                tmp = Path(tmp); src = tmp / "scene.glb"; config = tmp / "scene.json"
                src.write_bytes(glb); config.write_text(json.dumps(payload), encoding="utf-8")
                output = PROJECTS / (name + ".blend")
                script = ROOT / "scripts" / "blender_scene_builder.py"
                cmd = [blender, "--background", "--python", str(script), "--", "--input", str(src), "--config", str(config), "--output", str(output)]
                try: result = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
                except FileNotFoundError: return self._send(503, {"error":"Blender não encontrado. Instale Blender ou defina BLENDER_BIN com o caminho do executável."})
                except subprocess.TimeoutExpired: return self._send(504, {"error":"O Blender excedeu o limite de 10 minutos."})
                if result.returncode or not output.is_file():
                    return self._send(500, {"error":"O Blender não conseguiu gerar o projecto.", "details":(result.stderr or result.stdout)[-5000:]})
                return self._send(200, {"file":str(output.relative_to(ROOT)), "objects":len(payload.get("objects", [])), "blender_log":result.stdout[-2000:]})
        except json.JSONDecodeError: self._send(400, {"error":"JSON inválido."})
        except Exception as exc: self._send(500, {"error":str(exc)})
    def log_message(self, fmt, *args): print("[scene-editor]", fmt % args)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1"); parser.add_argument("--port", type=int, default=8765)
    args=parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"): raise SystemExit("Por segurança, o servidor só pode escutar em localhost.")
    print(f"Scene editor API: http://{args.host}:{args.port}")
    ThreadingHTTPServer((args.host,args.port),Handler).serve_forever()
if __name__=="__main__": main()

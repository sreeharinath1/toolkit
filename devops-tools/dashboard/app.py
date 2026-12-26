#!/usr/bin/env python3
"""Loopback-only control panel for the DevOps Toolkit Compose profiles."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "compose.yaml"
PORT = int(os.environ.get("TOOLKIT_DASHBOARD_PORT", "8765"))
SERVICES = {
    "jenkins": ("ci", "Jenkins", "CI/CD"),
    "sonarqube": ("quality", "SonarQube", "Code Quality"),
    "sonar-db": ("quality", "SonarQube PostgreSQL", "Code Quality"),
    "nexus": ("artifacts", "Nexus", "Artifacts"),
    "vault": ("secrets", "Vault (dev mode)", "Secrets Lab"),
    "prometheus": ("monitoring", "Prometheus", "Monitoring"),
    "grafana": ("monitoring", "Grafana", "Monitoring"),
    "alertmanager": ("monitoring", "Alertmanager", "Monitoring"),
    "node-exporter": ("monitoring", "Node Exporter", "Monitoring"),
    "cadvisor": ("monitoring", "cAdvisor", "Monitoring"),
    "blackbox-exporter": ("monitoring", "Blackbox Exporter", "Monitoring"),
    "loki": ("logging", "Loki", "Logging"),
    "alloy": ("logging", "Alloy", "Logging"),
    "elasticsearch": ("elk", "Elasticsearch", "ELK"),
    "kibana": ("elk", "Kibana", "ELK"),
}
GROUPS = {
    "ci": ("CI/CD", ["jenkins"]),
    "quality": ("Code Quality", ["sonarqube", "sonar-db"]),
    "monitoring": ("Monitoring", ["prometheus", "grafana", "alertmanager", "node-exporter", "cadvisor", "blackbox-exporter"]),
    "logging": ("Logging", ["loki", "alloy"]),
    "artifacts": ("Artifacts", ["nexus"]),
    "secrets": ("Secrets Lab", ["vault"]),
    "elk": ("ELK (resource-heavy)", ["elasticsearch", "kibana"]),
}
COMPOSE = Path(os.environ.get("TOOLKIT_COMPOSE_FILE", str(COMPOSE)))
BASE = ["docker", "compose"] if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0 else ["docker-compose"]
BASE += ["-f", str(COMPOSE)]

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DevOps Toolkit Control Center</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#131c31;--line:#263653;--muted:#91a2bd;--text:#edf3ff;--blue:#68a7ff;--green:#36d399;--red:#fb7185}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#1c3154 0,transparent 42%),var(--bg);color:var(--text);font:15px/1.5 system-ui,Segoe UI,sans-serif}
main{max-width:1100px;margin:auto;padding:32px 20px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{font-size:clamp(26px,4vw,40px);margin:0}.sub{color:var(--muted);margin:6px 0 24px}.pill{border:1px solid var(--line);padding:7px 12px;border-radius:99px;color:var(--muted)}
.notice{background:#332a16;border:1px solid #665125;color:#ffe2a3;padding:12px 14px;border-radius:12px;margin:18px 0}
.group{margin-top:26px}.group h2{font-size:18px;margin:0 0 12px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:14px}
.card{background:linear-gradient(145deg,#17233b,#111a2d);border:1px solid var(--line);border-radius:16px;padding:17px;box-shadow:0 12px 28px #0002}
.name{font-size:17px;font-weight:700}.meta{color:var(--muted);font-size:12px;margin-top:3px}.state{display:flex;align-items:center;gap:8px;margin:14px 0;color:var(--muted);font-size:13px}
.dot{width:8px;height:8px;border-radius:50%;background:#64748b}.dot.running{background:var(--green);box-shadow:0 0 12px #36d39988}.dot.error{background:var(--red)}
.actions{display:flex;gap:8px}.btn{border:1px solid var(--line);background:#1d2d49;color:var(--text);padding:8px 13px;border-radius:9px;cursor:pointer;font-weight:650}.btn.start{background:#123d38;border-color:#21675b}.btn.stop{background:#40202c;border-color:#713448}.btn:disabled{opacity:.45;cursor:wait}
.groupbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:12px 0}.small{font-size:12px;color:var(--muted)}#message{position:sticky;bottom:12px;margin-top:18px;padding:12px;background:#162640;border:1px solid var(--line);border-radius:10px;display:none}
@media(max-width:520px){main{padding:22px 14px}.groupbar{align-items:flex-start;flex-direction:column}}
</style></head><body><main>
<div class="top"><div><h1>DevOps Toolkit</h1><div class="sub">Control Center · Start only what you need</div></div><span class="pill" id="summary">Loading status…</span></div>
<div class="notice">This panel is designed for localhost access only. Connect through an SSH tunnel; do not expose port 8765 to the internet. Vault runs in development mode only.</div>
<div id="groups"></div><div id="message" role="status"></div>
</main><script>
const groups = [
 ["CI/CD","ci"],["Code Quality","quality"],["Monitoring","monitoring"],["Logging","logging"],["Artifacts","artifacts"],["Secrets Lab","secrets"],["ELK · resource-heavy","elk"]
];
const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt)n.textContent=txt;return n};
async function request(url,body){const r=await fetch(url,{method:body?"POST":"GET",headers:body?{"Content-Type":"application/json"}:{},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw Error(j.error||"Request failed");return j}
function message(s){const n=document.getElementById("message");n.textContent=s;n.style.display="block";setTimeout(()=>n.style.display="none",6500)}
async function action(kind,target,button){button.disabled=true;try{const r=await request("/api/action",{kind,target});message(r.message);await refresh()}catch(e){message(e.message)}finally{button.disabled=false}}
async function refresh(){try{const data=await request("/api/status");document.getElementById("summary").textContent=data.running+" / "+data.total+" services running";
const root=document.getElementById("groups");root.replaceChildren();
for(const [label,key] of groups){const section=el("section","group");const bar=el("div","groupbar");bar.append(el("h2","",label));const controls=el("div","actions");
for(const [kind,title] of [["start","Start group"],["stop","Stop group"]]){const b=el("button","btn "+(kind==="start"?"start":"stop"),title);b.onclick=()=>action(kind,"group:"+key,b);controls.append(b)}
bar.append(controls);section.append(bar);const grid=el("div","grid");
for(const s of data.services.filter(x=>x.group===key)){const card=el("article","card");card.append(el("div","name",s.label),el("div","meta",s.id));const state=el("div","state");state.append(el("span","dot "+(s.running?"running":s.error?"error":"" )));state.append(el("span","",s.status));card.append(state);const buttons=el("div","actions");
for(const [kind,label] of [["start","Start"],["stop","Stop"]]){const b=el("button","btn "+(kind==="start"?"start":"stop"),label);b.disabled=kind==="start"?s.running:!s.running;b.onclick=()=>action(kind,s.id,b);buttons.append(b)}
card.append(buttons);grid.append(card)}section.append(grid);root.append(section)}
}catch(e){document.getElementById("summary").textContent="Status unavailable";message(e.message)}}
refresh();setInterval(refresh,12000);
</script></body></html>"""

def compose(*args, timeout=90):
    return subprocess.run(BASE + list(args), cwd=ROOT, text=True, capture_output=True, timeout=timeout)

def status():
    # Inspect every Compose profile; otherwise inactive profiles are omitted.
    result = compose("--profile", "*", "ps", "-a", "--format", "json")
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "Docker Compose status failed")[-1800:])
    raw = result.stdout.strip()
    try:
        parsed = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines() if line.strip()]
        rows = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse Docker Compose status output: {exc}") from exc
    by_service = {}
    for row in rows:
        name = row.get("Service") or row.get("Name", "")
        by_service[name] = row
    services = []
    for sid, (profile, label, group) in SERVICES.items():
        row = by_service.get(sid, {})
        state = (row.get("State") or row.get("Status") or "stopped").lower()
        running = state.startswith("running") or state.startswith("up")
        services.append({"id": sid, "label": label, "group": next((k for k,v in GROUPS.items() if sid in v[1]), ""), "running": running, "status": "Running" if running else ("Exited" if "exit" in state else "Stopped")})
    return {"services": services, "running": sum(s["running"] for s in services), "total": len(services)}

class Handler(BaseHTTPRequestHandler):
    def send(self, code, payload, content_type="application/json; charset=utf-8"):
        body = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
        self.send_response(code); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/status":
            try:
                self.send(200, status())
            except Exception as exc:
                self.send(503, {"error": str(exc)})
        else: self.send(404, {"error":"Not found"})
    def do_POST(self):
        if self.path != "/api/action": return self.send(404, {"error":"Not found"})
        # Reject cross-origin browser requests to reduce localhost CSRF exposure.
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and origin not in ("http://" + host, "https://" + host):
            return self.send(403, {"error":"Cross-origin actions are not allowed"})
        try:
            length = int(self.headers.get("Content-Length","0"))
            if length > 2048: return self.send(413, {"error":"Request too large"})
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                return self.send(400, {"error":"JSON body must be an object"})
            kind, target = data.get("kind"), data.get("target")
            if kind not in ("start","stop"): return self.send(400, {"error":"Invalid action"})
            if not isinstance(target, str):
                return self.send(400, {"error":"Target must be a service or group name"})
            if target.startswith("group:") and target[6:] in GROUPS:
                group = target[6:]; services = GROUPS[group][1]
            elif target in SERVICES:
                group = next(k for k,v in GROUPS.items() if target in v[1]); services = [target]
            else: return self.send(400, {"error":"Unknown service or group"})
            if kind == "start":
                # Enable the matching profile; Compose starts declared dependencies too.
                p = compose("--profile", group, "up", "-d", *services, timeout=600)
            else:
                p = compose("stop", *services, timeout=180)
            if p.returncode:
                return self.send(500, {"error":(p.stderr or p.stdout)[-1800:]})
            return self.send(200, {"message":f"{'Started' if kind=='start' else 'Stopped'}: {', '.join(services)}"})
        except Exception as exc:
            return self.send(500, {"error":str(exc)})
    def log_message(self, fmt, *args): print("%s - %s" % (self.address_string(), fmt % args))

if __name__ == "__main__":
    if not COMPOSE.exists(): raise SystemExit(f"Compose file not found: {COMPOSE}")
    print(f"Toolkit dashboard listening on http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

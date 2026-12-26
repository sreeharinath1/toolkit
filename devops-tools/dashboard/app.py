#!/usr/bin/env python3
"""Authenticated EC2 control panel for the DevOps Toolkit Compose profiles."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from threading import Thread
import base64
import hmac
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "compose.yaml"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
SECRET_KEYS = {"SONAR_DB_PASSWORD", "GRAFANA_ADMIN_PASSWORD", "VAULT_DEV_ROOT_TOKEN", "TOOLKIT_DASHBOARD_ADMIN_PASSWORD"}
CONFIG_KEYS = {
    "TOOLKIT_DASHBOARD_BIND", "TOOLKIT_DASHBOARD_PORT", "TOOLKIT_DASHBOARD_ADMIN_PASSWORD",
    "BIND_IP", "JENKINS_HTTP_PORT", "SONAR_PORT", "NEXUS_PORT", "GRAFANA_PORT",
    "PROMETHEUS_PORT", "ALERTMANAGER_PORT", "VAULT_PORT", "KIBANA_PORT",
    "ELASTIC_PORT", "LOKI_PORT", "SONAR_DB_PASSWORD", "GRAFANA_ADMIN_PASSWORD",
    "VAULT_DEV_ROOT_TOKEN",
}
PORT_KEYS = {"TOOLKIT_DASHBOARD_PORT", "JENKINS_HTTP_PORT", "SONAR_PORT", "NEXUS_PORT",
             "GRAFANA_PORT", "PROMETHEUS_PORT", "ALERTMANAGER_PORT", "VAULT_PORT",
             "KIBANA_PORT", "ELASTIC_PORT", "LOKI_PORT"}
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
    "alloy": ("logging", "Grafana Alloy", "Logging"),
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


def parse_env(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def write_env(values):
    lines = ENV_EXAMPLE.read_text().splitlines() if ENV_EXAMPLE.exists() else []
    seen = set()
    output = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in values:
                output.append(key + "=" + values[key])
                seen.add(key)
                continue
        output.append(line)
    for key, value in values.items():
        if key not in seen:
            output.append(key + "=" + value)
    temp = ENV_FILE.with_suffix(".env.tmp")
    temp.write_text("\n".join(output) + "\n")
    temp.chmod(0o600)
    temp.replace(ENV_FILE)
    ENV_FILE.chmod(0o600)


def ensure_env():
    if not ENV_EXAMPLE.exists():
        raise SystemExit("Missing .env.example; cannot initialize Toolkit configuration.")
    values = parse_env(ENV_FILE)
    example = parse_env(ENV_EXAMPLE)
    created = not ENV_FILE.exists()
    admin_password_generated = not values.get("TOOLKIT_DASHBOARD_ADMIN_PASSWORD") or values.get("TOOLKIT_DASHBOARD_ADMIN_PASSWORD") == "CHANGE_ME"
    for key, value in example.items():
        if key not in values or not values[key] or values[key] == "CHANGE_ME":
            values[key] = value
    for key in SECRET_KEYS:
        if not values.get(key) or values[key] == "CHANGE_ME":
            values[key] = token_urlsafe(28 if key != "VAULT_DEV_ROOT_TOKEN" else 24)
    values.setdefault("TOOLKIT_DASHBOARD_BIND", "0.0.0.0")
    values.setdefault("TOOLKIT_DASHBOARD_PORT", "8765")
    values.setdefault("BIND_IP", "127.0.0.1")
    write_env(values)
    for key, value in values.items():
        os.environ[key] = value
    return created, values, admin_password_generated


ENV_CREATED, ENV_VALUES, ADMIN_PASSWORD_GENERATED = ensure_env()
PORT = int(os.environ.get("TOOLKIT_DASHBOARD_PORT", "8765"))
BIND = os.environ.get("TOOLKIT_DASHBOARD_BIND", "0.0.0.0")
COMPOSE = Path(os.environ.get("TOOLKIT_COMPOSE_FILE", str(COMPOSE)))
try:
    compose_plugin_available = subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0
except OSError:
    compose_plugin_available = False
BASE = ["docker", "compose"] if compose_plugin_available else ["docker-compose"]
BASE += ["-f", str(COMPOSE)]

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DevOps Toolkit Control Center</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#131c31;--line:#263653;--muted:#91a2bd;--text:#edf3ff;--blue:#68a7ff;--green:#36d399;--red:#fb7185}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#1c3154 0,transparent 42%),var(--bg);color:var(--text);font:15px/1.5 system-ui,Segoe UI,sans-serif}
main{max-width:1100px;margin:auto;padding:32px 20px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{font-size:clamp(26px,4vw,40px);margin:0}.sub{color:var(--muted);margin:6px 0 24px}.pill{border:1px solid var(--line);padding:7px 12px;border-radius:99px;color:var(--muted)}
.notice{background:#172c43;border:1px solid #315477;color:#c8e3ff;padding:12px 14px;border-radius:12px;margin:18px 0}
.group{margin-top:26px}.group h2{font-size:18px;margin:0 0 12px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:14px}
.card{background:linear-gradient(145deg,#17233b,#111a2d);border:1px solid var(--line);border-radius:16px;padding:17px;box-shadow:0 12px 28px #0002}
.name{font-size:17px;font-weight:700}.meta{color:var(--muted);font-size:12px;margin-top:3px}.state{display:flex;align-items:center;gap:8px;margin:14px 0;color:var(--muted);font-size:13px}
.dot{width:8px;height:8px;border-radius:50%;background:#64748b}.dot.running{background:var(--green);box-shadow:0 0 12px #36d39988}.dot.error{background:var(--red)}
.actions{display:flex;gap:8px;flex-wrap:wrap}.btn{border:1px solid var(--line);background:#1d2d49;color:var(--text);padding:8px 13px;border-radius:9px;cursor:pointer;font-weight:650}.btn.start{background:#123d38;border-color:#21675b}.btn.stop{background:#40202c;border-color:#713448}.btn:disabled{opacity:.45;cursor:wait}
.groupbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:12px 0}.small{font-size:12px;color:var(--muted)}
details{margin:18px 0;background:#111b30;border:1px solid var(--line);border-radius:14px;padding:15px}summary{cursor:pointer;font-weight:700;font-size:17px}
.formgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-top:16px}.field{display:flex;flex-direction:column;gap:5px}.field label{font-size:13px;color:#c7d5ea}.field input,.field select{width:100%;background:#0b1426;border:1px solid #344766;color:var(--text);border-radius:8px;padding:10px}
.formactions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}.hint{font-size:12px;color:var(--muted)}#message{position:sticky;bottom:12px;margin-top:18px;padding:12px;background:#162640;border:1px solid var(--line);border-radius:10px;display:none}
@media(max-width:520px){main{padding:22px 14px}.groupbar{align-items:flex-start;flex-direction:column}}
</style></head><body><main>
<div class="top"><div><h1>DevOps Toolkit</h1><div class="sub">Control Center · Start only what you need</div></div><span class="pill" id="summary">Loading status…</span></div>
<div class="notice">Configure passwords, service ports and network binding here. Dashboard access is password-protected. Keep EC2 Security Group inbound rules restricted to your own IP. Vault runs in development mode only.</div>
<details id="settings"><summary>⚙ Toolkit configuration · passwords · network · ports</summary>
<div class="hint">Dashboard bind, port and login changes require a dashboard restart. Grafana and SonarDB passwords are rotated live when their containers are running; if stopped, saved values are used for first initialization (existing volumes may need the service started before rotating). Changing the Vault dev token recreates Vault and resets its development state.</div>
<form id="configForm"><div class="formgrid" id="configFields"></div><div class="formactions"><button class="btn start" type="submit">Save configuration</button><button class="btn" type="button" id="reloadConfig">Reload saved values</button><span class="hint">Secrets are stored in devops-tools/.env with file permissions 0600. Never commit this file.</span></div></form>
</details>
<div id="groups"></div><div id="message" role="status"></div>
</main><script>
const groups=[["CI/CD","ci"],["Code Quality","quality"],["Monitoring","monitoring"],["Logging","logging"],["Artifacts","artifacts"],["Secrets Lab","secrets"],["ELK · resource-heavy","elk"]];
const fields=[
["TOOLKIT_DASHBOARD_BIND","Dashboard bind address","select",["0.0.0.0","127.0.0.1"]],
["TOOLKIT_DASHBOARD_PORT","Dashboard port","number"],
["TOOLKIT_DASHBOARD_ADMIN_PASSWORD","Dashboard login password","password"],
["BIND_IP","Tool web UI bind address","select",["127.0.0.1","0.0.0.0"]],
["JENKINS_HTTP_PORT","Jenkins port","number"],["SONAR_PORT","SonarQube port","number"],["NEXUS_PORT","Nexus port","number"],
["GRAFANA_PORT","Grafana port","number"],["PROMETHEUS_PORT","Prometheus port","number"],["ALERTMANAGER_PORT","Alertmanager port","number"],
["VAULT_PORT","Vault port","number"],["KIBANA_PORT","Kibana port","number"],["ELASTIC_PORT","Elasticsearch port","number"],["LOKI_PORT","Loki port","number"],
["GRAFANA_ADMIN_PASSWORD","Grafana admin password (user: admin)","password"],
["SONAR_DB_PASSWORD","SonarQube database password","password"],
["VAULT_DEV_ROOT_TOKEN","Vault dev root token","password"]
];
const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt)n.textContent=txt;return n};
async function request(url,body){const r=await fetch(url,{method:body?"POST":"GET",headers:body?{"Content-Type":"application/json"}:{},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw Error(j.error||"Request failed");return j}
function message(s){const n=document.getElementById("message");n.textContent=s;n.style.display="block"}
function renderConfig(data){const root=document.getElementById("configFields");root.replaceChildren();for(const [key,label,type,opts] of fields){const wrap=el("div","field");const l=el("label","",label);l.htmlFor=key;wrap.append(l);let input;if(type==="select"){input=document.createElement("select");for(const opt of opts){const o=document.createElement("option");o.value=opt;o.textContent=opt;input.append(o)}}else{input=document.createElement("input");input.type=type;input.autocomplete="new-password";if(type==="number"){input.min="1";input.max="65535"}}input.id=key;input.name=key;input.value=data[key]||"";wrap.append(input);if(type==="password"){const show=el("button","btn","Show");show.type="button";show.onclick=()=>{input.type=input.type==="password"?"text":"password";show.textContent=input.type==="password"?"Show":"Hide"};wrap.append(show)}root.append(wrap)}}
async function loadConfig(){try{renderConfig(await request("/api/config"))}catch(e){message("Could not load configuration: "+e.message)}}
document.getElementById("configForm").onsubmit=async e=>{e.preventDefault();const data={};for(const [key] of fields)data[key]=document.getElementById(key).value;try{const r=await request("/api/config",data);message(r.message)}catch(err){message(err.message)}};
document.getElementById("reloadConfig").onclick=loadConfig;
async function action(kind,target,button){button.disabled=true;try{const r=await request("/api/action",{kind,target});message(r.message);await refresh()}catch(e){message(e.message)}finally{button.disabled=false}}
async function refresh(){try{const data=await request("/api/status");document.getElementById("summary").textContent=data.running+" / "+data.total+" services running";const root=document.getElementById("groups");root.replaceChildren();
for(const [label,key] of groups){const section=el("section","group");const bar=el("div","groupbar");bar.append(el("h2","",label));const controls=el("div","actions");
for(const [kind,title] of [["start","Start group"],["stop","Stop group"]]){const b=el("button","btn "+(kind==="start"?"start":"stop"),title);b.onclick=()=>action(kind,"group:"+key,b);controls.append(b)}
bar.append(controls);section.append(bar);const grid=el("div","grid");
for(const s of data.services.filter(x=>x.group===key)){const card=el("article","card");card.append(el("div","name",s.label),el("div","meta",s.id));const state=el("div","state");state.append(el("span","dot "+(s.running?"running":"")));state.append(el("span","",s.status));card.append(state);const buttons=el("div","actions");
for(const [kind,label] of [["start","Start"],["stop","Stop"]]){const b=el("button","btn "+(kind==="start"?"start":"stop"),label);b.disabled=kind==="start"?s.running:!s.running;b.onclick=()=>action(kind,s.id,b);buttons.append(b)}card.append(buttons);grid.append(card)}section.append(grid);root.append(section)}
}catch(e){document.getElementById("summary").textContent="Status unavailable";message("Docker status: "+e.message)}}
loadConfig();refresh();setInterval(refresh,12000);
</script></body></html>"""


def compose(*args, timeout=90):
    return subprocess.run(BASE + list(args), cwd=ROOT, text=True, capture_output=True, timeout=timeout)


def running_services():
    result = compose("--profile", "*", "ps", "--format", "json")
    if result.returncode != 0:
        return set()
    raw = result.stdout.strip()
    if not raw:
        return set()
    try:
        rows = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines() if line.strip()]
    except json.JSONDecodeError:
        return set()
    if not isinstance(rows, list):
        rows = [rows]
    return {
        row.get("Service") or row.get("Name", "")
        for row in rows
        if (row.get("State") or row.get("Status") or "").lower().startswith(("running", "up"))
    }


def status():
    result = compose("--profile", "*", "ps", "-a", "--format", "json")
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "Docker Compose status failed")[-1800:])
    raw = result.stdout.strip()
    try:
        parsed = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines() if line.strip()]
        rows = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError as exc:
        raise RuntimeError("Could not parse Docker Compose status output: " + str(exc)) from exc
    by_service = {}
    for row in rows:
        by_service[row.get("Service") or row.get("Name", "")] = row
    services = []
    for sid, (_, label, _) in SERVICES.items():
        row = by_service.get(sid, {})
        state = (row.get("State") or row.get("Status") or "stopped").lower()
        running = state.startswith("running") or state.startswith("up")
        services.append({"id": sid, "label": label, "group": next((k for k, v in GROUPS.items() if sid in v[1]), ""),
                         "running": running, "status": "Running" if running else ("Exited" if "exit" in state else "Stopped")})
    return {"services": services, "running": sum(s["running"] for s in services), "total": len(services)}


def config_values():
    values = parse_env(ENV_FILE)
    return {key: values.get(key, "") for key in CONFIG_KEYS}


class Handler(BaseHTTPRequestHandler):
    def authorized(self):
        expected = "Basic " + base64.b64encode(("admin:" + os.environ["TOOLKIT_DASHBOARD_ADMIN_PASSWORD"]).encode()).decode()
        supplied = self.headers.get("Authorization", "")
        if hmac.compare_digest(supplied, expected):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="DevOps Toolkit", charset="UTF-8"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def send(self, code, payload, content_type="application/json; charset=utf-8"):
        body = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.authorized():
            return
        if self.path == "/":
            self.send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/status":
            try:
                self.send(200, status())
            except Exception as exc:
                self.send(503, {"error": str(exc)})
        elif self.path == "/api/config":
            self.send(200, config_values())
        else:
            self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.authorized():
            return
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and origin not in ("http://" + host, "https://" + host):
            return self.send(403, {"error": "Cross-origin requests are not allowed"})
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            return self.send(415, {"error": "Content-Type must be application/json"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 8192:
                return self.send(413, {"error": "Request size is invalid"})
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                return self.send(400, {"error": "JSON body must be an object"})
            if self.path == "/api/config":
                unknown = set(data) - CONFIG_KEYS
                if unknown:
                    return self.send(400, {"error": "Unsupported configuration keys: " + ", ".join(sorted(unknown))})
                values = parse_env(ENV_FILE)
                for key, value in data.items():
                    if not isinstance(value, str):
                        return self.send(400, {"error": key + " must be text"})
                    value = value.strip()
                    if key in PORT_KEYS:
                        if not value.isdigit() or not 1 <= int(value) <= 65535:
                            return self.send(400, {"error": key + " must be a port from 1 to 65535"})
                    if key in ("TOOLKIT_DASHBOARD_BIND", "BIND_IP") and value not in ("127.0.0.1", "0.0.0.0"):
                        return self.send(400, {"error": key + " must be 127.0.0.1 or 0.0.0.0"})
                    if key in SECRET_KEYS and not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", value):
                        return self.send(400, {"error": key + " must be 16-128 characters using letters, numbers, _ or -"})
                    if "\n" in value or "\r" in value:
                        return self.send(400, {"error": "Newlines are not allowed in settings"})
                    values[key] = value
                configured_ports = [values.get(key, "") for key in PORT_KEYS]
                if len(configured_ports) != len(set(configured_ports)):
                    return self.send(400, {"error": "Each dashboard and service port must be unique"})
                previous = parse_env(ENV_FILE)
                write_env(values)
                notes = []
                running = running_services()
                if values.get("GRAFANA_ADMIN_PASSWORD") != previous.get("GRAFANA_ADMIN_PASSWORD"):
                    if "grafana" in running:
                        rotated = compose("exec", "-T", "grafana", "grafana", "cli", "admin", "reset-admin-password",
                                          values["GRAFANA_ADMIN_PASSWORD"], timeout=90)
                        if rotated.returncode:
                            notes.append("Grafana password saved in .env but live rotation failed: " +
                                         (rotated.stderr or rotated.stdout)[-700:])
                    else:
                        notes.append("Grafana is stopped. A fresh Grafana volume will use this password; for an existing volume, start Grafana and save the password again to rotate its stored login.")
                if values.get("SONAR_DB_PASSWORD") != previous.get("SONAR_DB_PASSWORD"):
                    if "sonar-db" in running:
                        sql = "ALTER USER sonar WITH PASSWORD '" + values["SONAR_DB_PASSWORD"].replace("'", "''") + "';"
                        rotated = compose("exec", "-T", "sonar-db", "psql", "-U", "sonar", "-d", "sonar", "-c", sql, timeout=90)
                        if rotated.returncode:
                            notes.append("SonarDB password saved in .env but live database rotation failed: " +
                                         (rotated.stderr or rotated.stdout)[-700:])
                        elif "sonarqube" in running:
                            restarted = compose("--profile", "quality", "up", "-d", "--force-recreate", "sonarqube", timeout=600)
                            if restarted.returncode:
                                notes.append("SonarDB password was rotated; SonarQube recreation failed. Start the SonarQube service again.")
                    else:
                        notes.append("SonarDB is stopped. A fresh database volume will use this password; for an existing volume, start Code Quality and save the password again to rotate the stored database user.")
                if values.get("VAULT_DEV_ROOT_TOKEN") != previous.get("VAULT_DEV_ROOT_TOKEN") and "vault" in running:
                    restarted = compose("--profile", "secrets", "up", "-d", "--force-recreate", "vault", timeout=180)
                    if restarted.returncode:
                        notes.append("Vault token was saved but Vault restart failed: " + (restarted.stderr or restarted.stdout)[-500:])
                    else:
                        notes.append("Vault dev container restarted; its in-memory development secrets were reset.")
                message = "Configuration saved. Restart the dashboard to apply dashboard bind, port or login changes. Service ports apply when services are recreated."
                if notes:
                    message += " " + " ".join(notes)
                return self.send(200, {"message": message})
            if self.path != "/api/action":
                return self.send(404, {"error": "Not found"})
            kind, target = data.get("kind"), data.get("target")
            if kind not in ("start", "stop") or not isinstance(target, str):
                return self.send(400, {"error": "Invalid action"})
            if target.startswith("group:") and target[6:] in GROUPS:
                group = target[6:]
                services = GROUPS[group][1]
            elif target in SERVICES:
                group = SERVICES[target][0]
                services = [target]
            else:
                return self.send(400, {"error": "Unknown service or group"})
            if kind == "start":
                result = compose("--profile", group, "up", "-d", *services, timeout=600)
            else:
                result = compose("stop", *services, timeout=180)
            if result.returncode:
                return self.send(500, {"error": (result.stderr or result.stdout)[-1800:]})
            return self.send(200, {"message": ("Started" if kind == "start" else "Stopped") + ": " + ", ".join(services)})
        except Exception as exc:
            return self.send(500, {"error": str(exc)})

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    if not COMPOSE.exists():
        raise SystemExit("Compose file not found: " + str(COMPOSE))
    if ENV_CREATED:
        print("Created .env with generated secrets (permissions 0600).")
    if ADMIN_PASSWORD_GENERATED:
        print("Dashboard username: admin")
        print("Dashboard initial password: " + os.environ["TOOLKIT_DASHBOARD_ADMIN_PASSWORD"])
        print("Save this password now; it can be changed in Dashboard Settings.")
    print("Toolkit dashboard listening on http://" + BIND + ":" + str(PORT))
    print("Restrict the EC2 Security Group to your own public IP.")
    ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()

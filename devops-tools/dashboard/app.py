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
import time

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "compose.yaml"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
SECRET_KEYS = {"SONAR_DB_PASSWORD", "GRAFANA_ADMIN_PASSWORD", "VAULT_DEV_ROOT_TOKEN", "TOOLKIT_DASHBOARD_ADMIN_PASSWORD"}
CONFIG_KEYS = {
    "TOOLKIT_DASHBOARD_BIND", "TOOLKIT_DASHBOARD_PORT", "TOOLKIT_DASHBOARD_ADMIN_PASSWORD",
    "BIND_IP", "JENKINS_HTTP_PORT", "SONAR_PORT", "NEXUS_PORT", "GRAFANA_PORT",
    "NODE_EXPORTER_PORT", "CADVISOR_PORT", "BLACKBOX_PORT", "ALLOY_PORT",
    "PROMETHEUS_PORT", "ALERTMANAGER_PORT", "VAULT_PORT", "KIBANA_PORT",
    "ELASTIC_PORT", "LOKI_PORT", "SONAR_DB_PASSWORD", "GRAFANA_ADMIN_PASSWORD",
    "VAULT_DEV_ROOT_TOKEN", "JENKINS_IMAGE", "SONAR_IMAGE", "POSTGRES_IMAGE", "NEXUS_IMAGE",
    "VAULT_IMAGE", "PROM_IMAGE", "GRAFANA_IMAGE", "ALERT_IMAGE", "NODE_EXPORTER_IMAGE",
    "CADVISOR_IMAGE", "BLACKBOX_IMAGE", "LOKI_IMAGE", "ALLOY_IMAGE", "TRIVY_IMAGE",
    "ELASTIC_IMAGE", "KIBANA_IMAGE",
}
PORT_KEYS = {"TOOLKIT_DASHBOARD_PORT", "JENKINS_HTTP_PORT", "SONAR_PORT", "NEXUS_PORT",
             "GRAFANA_PORT", "PROMETHEUS_PORT", "ALERTMANAGER_PORT", "VAULT_PORT",
             "KIBANA_PORT", "ELASTIC_PORT", "LOKI_PORT", "NODE_EXPORTER_PORT", "CADVISOR_PORT", "BLACKBOX_PORT", "ALLOY_PORT"}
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
        value = value.strip()
        # Docker Compose .env supports single-quoted literal values and \\' escapes.
        if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
            value = value[1:-1].replace("\\'", "'").replace("\\\\", "\\")
        elif len(value) >= 2 and value[0] == '"' and value[-1] == '"':
            value = value[1:-1].replace("\\n", "\n").replace("\\r", "\r").replace('\\"', '"').replace("\\\\", "\\")
        values[key.strip()] = value
    return values


def env_encode(value):
    value = str(value)
    if re.fullmatch(r"[A-Za-z0-9_./:@%+=,-]*", value):
        return value
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def write_env(values):
    # Keep the user's existing .env comments and custom entries; append new template defaults.
    lines = ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else []
    if not lines and ENV_EXAMPLE.exists():
        lines = ENV_EXAMPLE.read_text().splitlines()
    template = ENV_EXAMPLE.read_text().splitlines() if ENV_EXAMPLE.exists() else []
    existing_keys = {
        line.split("=", 1)[0].strip()
        for line in lines
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }
    for line in template:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key not in existing_keys:
                lines.append(line)
                existing_keys.add(key)
    output = []
    written = set()
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in values:
                output.append(key + "=" + env_encode(values[key]))
                written.add(key)
                continue
        output.append(line)
    for key, value in values.items():
        if key not in written:
            output.append(key + "=" + env_encode(value))
    temp = ENV_FILE.with_name(".env.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        handle.write("\n".join(output) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    temp.chmod(0o600)
    temp.replace(ENV_FILE)
    ENV_FILE.chmod(0o600)
    persisted = parse_env(ENV_FILE)
    missing = [key for key, value in values.items() if persisted.get(key) != str(value)]
    if missing:
        raise RuntimeError("Configuration verification failed for: " + ", ".join(missing))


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
    values.setdefault("BIND_IP", "0.0.0.0")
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
ACTIVE_SERVER = None

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DevOps Toolkit Control Center</title>
<style>
:root{color-scheme:dark;--bg:#080e19;--panel:#121e31;--line:#293c57;--muted:#93a7c1;--text:#edf4ff;--cyan:#63d7e6;--green:#48d6a0;--red:#ff718b}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(850px 480px at 60% -10%,#1b3b60,transparent 68%),var(--bg);color:var(--text);font:14px/1.5 Inter,system-ui,Segoe UI,sans-serif}button,input,select{font:inherit}
.layout{display:grid;grid-template-columns:230px 1fr;min-height:100vh}aside{background:#0b1422;border-right:1px solid var(--line);padding:22px 14px;position:sticky;top:0;height:100vh}.brand{padding:5px 10px 24px;font-weight:850;letter-spacing:1px}.brand span{display:block;color:var(--muted);font-size:10px;font-weight:500;letter-spacing:2px}.nav{display:block;padding:11px 13px;margin:4px 0;border-radius:9px;color:#aabbd1;cursor:pointer}.nav.active,.nav:hover{background:#1b304b;color:white}.nav b{color:var(--cyan);margin-right:10px}.sidefoot{position:absolute;bottom:20px;color:#788ba5;font-size:11px;line-height:1.8;padding:0 10px}
main{max-width:1450px;width:100%;padding:28px clamp(16px,3vw,42px) 60px;margin:auto;min-width:0}.top{display:flex;justify-content:space-between;align-items:center;gap:15px;flex-wrap:wrap}.eyebrow{font-size:10px;letter-spacing:2px;color:var(--cyan);font-weight:800}.top h1{font-size:clamp(25px,3vw,35px);margin:4px 0}.muted{color:var(--muted)}.subtitle{color:var(--muted)}.pill{border:1px solid #285b53;background:#10332f;color:#8de5c7;border-radius:99px;padding:7px 12px;font-size:12px}
.hero{margin:22px 0 18px;padding:21px 23px;border:1px solid #315477;border-radius:16px;background:linear-gradient(110deg,#183656,#13253b 70%,#12323a);display:flex;justify-content:space-between;gap:15px;align-items:center}.hero h2{margin:0 0 4px;font-size:19px}.hero p{margin:0;color:#b3c7dd;max-width:700px}.hero strong{font-size:28px;color:#a3dff0}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 26px}.stat,.card,.panel{background:linear-gradient(145deg,#15243a,#101a2a);border:1px solid var(--line);border-radius:14px;padding:16px}.stat small{color:var(--muted)}.stat strong{display:block;font-size:27px;margin:5px 0}.sectionhead{display:flex;justify-content:space-between;align-items:end;margin:26px 0 12px}.sectionhead h2{margin:0;font-size:19px}.sectionhead p{margin:4px 0 0;color:var(--muted);font-size:12px}
.group{margin:22px 0}.groupbar{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:10px}.groupbar h3{margin:0;font-size:15px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:12px}.card{transition:.2s}.card:hover{border-color:#52759b;transform:translateY(-2px)}.name{font-weight:750}.serviceid{font-size:11px;color:#8297b3}.status{display:flex;gap:8px;align-items:center;color:var(--muted);font-size:12px;margin:15px 0}.dot{width:8px;height:8px;border-radius:50%;background:#667991}.dot.up{background:var(--green);box-shadow:0 0 10px #48d6a088}.actions{display:flex;gap:7px;flex-wrap:wrap}.btn{border:1px solid #344b69;background:#1b2d47;color:#eef5ff;padding:8px 12px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer}.btn.primary{background:#145a53;border-color:#26796d}.btn.stop{background:#402432;border-color:#704052}.btn:disabled{opacity:.4;cursor:not-allowed}
.page{display:none}.page.active{display:block}.settingshead h2{font-size:25px;margin:0}.settingshead p{color:var(--muted);margin:5px 0 18px}.callout{border:1px solid #6a572f;background:#2b2417;color:#f4d89a;padding:12px;border-radius:10px;font-size:12px;margin:12px 0 16px}.configlayout{display:grid;grid-template-columns:175px 1fr;gap:15px}.confignav{position:sticky;top:14px;align-self:start;border:1px solid var(--line);background:#101b2c;padding:8px;border-radius:12px}.confignav button{display:block;width:100%;text-align:left;border:0;background:none;color:#aebed2;padding:10px;border-radius:8px;cursor:pointer}.confignav button.active,.confignav button:hover{background:#1b304b;color:white}.configsection{scroll-margin-top:15px;margin-bottom:13px}.configsection h3{margin:0;font-size:15px}.desc{color:var(--muted);font-size:12px;margin:4px 0 15px}.formgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:15px}.field{min-width:0;display:flex;flex-direction:column;gap:6px}.field label{font-size:12px;font-weight:650;color:#cbd9eb}.field input,.field select{width:100%;min-width:0;background:#091321;color:var(--text);border:1px solid #344b68;border-radius:8px;padding:10px;outline:none}.field input:focus,.field select:focus{border-color:#68b1ff;box-shadow:0 0 0 3px #68b1ff20}.field small{font-size:10px;color:#8499b5}.secretrow{display:flex;gap:6px}.secretrow input{flex:1}.sticky{position:sticky;bottom:12px;background:#0c1728ed;border:1px solid #354b68;padding:11px;border-radius:11px;display:flex;gap:9px;align-items:center;flex-wrap:wrap;backdrop-filter:blur(12px)}.hint{font-size:11px;color:var(--muted)}.empty{border:1px dashed #405572;border-radius:10px;padding:18px;color:var(--muted)}
#message{display:none;position:fixed;right:20px;bottom:20px;z-index:5;max-width:min(550px,calc(100vw - 40px));white-space:pre-wrap;background:#172b45;border:1px solid #45688d;border-radius:11px;padding:14px;box-shadow:0 16px 45px #0009}
@media(max-width:820px){.layout{grid-template-columns:1fr}aside{height:auto;position:relative;padding:10px;border-right:0;border-bottom:1px solid var(--line)}.brand{padding:3px 8px 10px}.brand span,.sidefoot{display:none}.navrow{display:flex;gap:5px;overflow:auto}.nav{white-space:nowrap;margin:0}.configlayout{grid-template-columns:1fr}.confignav{position:static;display:flex;overflow:auto}.confignav button{white-space:nowrap;width:auto}.stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:540px){main{padding:18px 12px}.formgrid{grid-template-columns:1fr}.cards{grid-template-columns:1fr}.hero{padding:16px}.stat{padding:12px}.stat strong{font-size:22px}}
</style></head><body><div class="layout"><aside><div class="brand">◈ DEVOPS TOOLKIT<span>EC2 CONTROL PLANE</span></div><div class="navrow"><div class="nav active" data-page="overview"><b>◫</b>Overview</div><div class="nav" data-page="services"><b>▦</b>Services</div><div class="nav" data-page="configuration"><b>⚙</b>Configuration</div></div><div class="sidefoot">LEARNING ENVIRONMENT<br>Docker Compose · EC2<br><span id="bindInfo">Dashboard active</span></div></aside>
<main><header class="top"><div><div class="eyebrow">INFRASTRUCTURE / CONTROL CENTER</div><h1 id="pageTitle">Your lab, under control.</h1><div class="subtitle" id="pageSub">Start only what you need. Monitor everything from one place.</div></div><div class="actions"><span class="pill">● Authenticated session</span><button class="btn" id="refreshBtn">↻ Refresh</button></div></header>
<div class="hero"><div><h2>Build. Run. Learn.</h2><p>Manage your DevOps learning environment with on-demand services, live port changes and centralized configuration.</p></div><strong>⌘</strong></div>
<section class="page active" id="page-overview"><div class="stats"><div class="stat"><small>RUNNING</small><strong id="runningCount">—</strong><small>Active containers</small></div><div class="stat"><small>STOPPED</small><strong id="stoppedCount">—</strong><small>Ready when needed</small></div><div class="stat"><small>MANAGED</small><strong id="totalCount">—</strong><small>Available services</small></div><div class="stat"><small>DOCKER ENGINE</small><strong id="engineState" style="font-size:19px">Checking</strong><small>Compose connection</small></div></div><div class="sectionhead"><div><h2>Service groups</h2><p>Start or stop a complete group, or control each service.</p></div></div><div id="overviewGroups"></div></section>
<section class="page" id="page-services"><div class="sectionhead"><div><h2>All services</h2><p>Individual runtime status and controls.</p></div></div><div id="allServices"></div></section>
<section class="page" id="page-configuration"><div class="settingshead"><div class="eyebrow">ENVIRONMENT MANAGEMENT</div><h2>Configuration</h2><p>Manage network, ports, credentials and container images.</p></div><div class="callout">Running tool port changes are applied automatically: the dashboard recreates only the affected service container and keeps its named volumes. Dashboard listener port/bind changes are saved for the next dashboard restart.</div>
<form id="configForm"><div class="configlayout"><div class="confignav" id="configNav"><button type="button" class="active" data-target="network">Network</button><button type="button" data-target="ports">Service ports</button><button type="button" data-target="credentials">Credentials</button><button type="button" data-target="images">Images</button></div><div>
<div class="panel configsection" id="network"><h3>Network & dashboard</h3><p class="desc">Dashboard listener and tool UI bind address.</p><div class="formgrid" id="networkFields"></div></div>
<div class="panel configsection" id="ports"><h3>Service port mapping</h3><p class="desc">Host-side ports. Running services are recreated automatically after save.</p><div class="formgrid" id="portFields"></div></div>
<div class="panel configsection" id="credentials"><h3>Credentials & secrets</h3><p class="desc">Generate strong values or enter your own. Existing active credentials are rotated where supported.</p><div class="formgrid" id="secretFields"></div></div>
<div class="panel configsection" id="images"><h3>Container images</h3><p class="desc">Image tags used the next time a service is started or recreated.</p><div class="formgrid" id="imageFields"></div></div>
<div class="sticky"><button class="btn primary" id="saveBtn" type="submit">Save & apply changes</button><button class="btn" id="reloadConfig" type="button">Discard changes</button><span class="hint">Stored in .env · permissions 0600 · excluded from Git</span></div>
</div></div></form></section><div id="message" role="status"></div></main></div>
<script>
const groups=[["CI/CD","ci"],["Code Quality","quality"],["Monitoring","monitoring"],["Logging","logging"],["Artifacts","artifacts"],["Secrets Lab","secrets"],["ELK · resource-heavy","elk"]];
const fields=[
{key:"TOOLKIT_DASHBOARD_BIND",label:"Dashboard bind address",type:"select",opts:["0.0.0.0","127.0.0.1"],section:"network",help:"Use 0.0.0.0 for EC2 public-IP access; restrict Security Group to your IP."},
{key:"TOOLKIT_DASHBOARD_PORT",label:"Dashboard port",type:"number",section:"network",help:"Control panel listener. It restarts automatically after save; reopen the new URL."},
{key:"BIND_IP",label:"Tool UI bind address",type:"select",opts:["127.0.0.1","0.0.0.0"],section:"network",help:"Keep loopback unless direct browser access to tool UIs is required."},
{key:"JENKINS_HTTP_PORT",label:"Jenkins host port",type:"number",section:"ports",service:"jenkins"},{key:"SONAR_PORT",label:"SonarQube host port",type:"number",section:"ports",service:"sonarqube"},{key:"NEXUS_PORT",label:"Nexus host port",type:"number",section:"ports",service:"nexus"},{key:"GRAFANA_PORT",label:"Grafana host port",type:"number",section:"ports",service:"grafana"},{key:"PROMETHEUS_PORT",label:"Prometheus host port",type:"number",section:"ports",service:"prometheus"},{key:"ALERTMANAGER_PORT",label:"Alertmanager host port",type:"number",section:"ports",service:"alertmanager"},{key:"VAULT_PORT",label:"Vault host port",type:"number",section:"ports",service:"vault"},{key:"KIBANA_PORT",label:"Kibana host port",type:"number",section:"ports",service:"kibana"},{key:"ELASTIC_PORT",label:"Elasticsearch host port",type:"number",section:"ports",service:"elasticsearch"},{key:"LOKI_PORT",label:"Loki host port",type:"number",section:"ports",service:"loki"},
{key:"NODE_EXPORTER_PORT",label:"Node Exporter host port",type:"number",section:"ports",service:"node-exporter"},{key:"CADVISOR_PORT",label:"cAdvisor host port",type:"number",section:"ports",service:"cadvisor"},{key:"BLACKBOX_PORT",label:"Blackbox Exporter host port",type:"number",section:"ports",service:"blackbox-exporter"},{key:"ALLOY_PORT",label:"Alloy UI host port",type:"number",section:"ports",service:"alloy"},
{key:"TOOLKIT_DASHBOARD_ADMIN_PASSWORD",label:"Dashboard admin password",type:"password",section:"credentials",help:"Login username: admin. New password takes effect after dashboard restart."},{key:"GRAFANA_ADMIN_PASSWORD",label:"Grafana admin password",type:"password",section:"credentials",help:"Grafana username: admin."},{key:"SONAR_DB_PASSWORD",label:"SonarQube database password",type:"password",section:"credentials"},{key:"VAULT_DEV_ROOT_TOKEN",label:"Vault development root token",type:"password",section:"credentials",help:"Development mode only. Changing this restarts Vault and resets its dev state."},
{key:"JENKINS_IMAGE",label:"Jenkins image",type:"text",section:"images"},{key:"SONAR_IMAGE",label:"SonarQube image",type:"text",section:"images"},{key:"POSTGRES_IMAGE",label:"PostgreSQL image",type:"text",section:"images"},{key:"NEXUS_IMAGE",label:"Nexus image",type:"text",section:"images"},{key:"VAULT_IMAGE",label:"Vault image",type:"text",section:"images"},{key:"PROM_IMAGE",label:"Prometheus image",type:"text",section:"images"},{key:"GRAFANA_IMAGE",label:"Grafana image",type:"text",section:"images"},{key:"ALERT_IMAGE",label:"Alertmanager image",type:"text",section:"images"},{key:"NODE_EXPORTER_IMAGE",label:"Node Exporter image",type:"text",section:"images"},{key:"CADVISOR_IMAGE",label:"cAdvisor image",type:"text",section:"images"},{key:"BLACKBOX_IMAGE",label:"Blackbox Exporter image",type:"text",section:"images"},{key:"LOKI_IMAGE",label:"Loki image",type:"text",section:"images"},{key:"ALLOY_IMAGE",label:"Alloy image",type:"text",section:"images"},{key:"TRIVY_IMAGE",label:"Trivy image",type:"text",section:"images"},{key:"ELASTIC_IMAGE",label:"Elasticsearch image",type:"text",section:"images"},{key:"KIBANA_IMAGE",label:"Kibana image",type:"text",section:"images"}
];
let saved={};let timer;
const el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!==undefined)n.textContent=x;return n};
async function req(url,data){const r=await fetch(url,{method:data?"POST":"GET",headers:data?{"Content-Type":"application/json"}:{},body:data?JSON.stringify(data):undefined,cache:"no-store"});const j=await r.json();if(!r.ok)throw Error(j.error||"Request failed");return j}
function toast(s){const n=document.getElementById("message");n.textContent=s;n.style.display="block";clearTimeout(timer);timer=setTimeout(()=>n.style.display="none",12000)}
function page(p){document.querySelectorAll(".page").forEach(x=>x.classList.toggle("active",x.id==="page-"+p));document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.page===p));const t={overview:["Your lab, under control.","Start only what you need. Monitor everything from one place."],services:["All services","Individual runtime status and controls."],configuration:["Configuration","Manage environment variables and apply runtime changes."]};document.getElementById("pageTitle").textContent=t[p][0];document.getElementById("pageSub").textContent=t[p][1]}
document.querySelectorAll(".nav").forEach(x=>x.onclick=()=>page(x.dataset.page));
document.querySelectorAll("#configNav button").forEach(x=>x.onclick=()=>{document.querySelectorAll("#configNav button").forEach(b=>b.classList.toggle("active",b===x));document.getElementById(x.dataset.target).scrollIntoView({behavior:"smooth"})});
function renderConfig(data){saved=data;for(const section of ["network","ports","credentials","images"]){const root=document.getElementById(section+"Fields");root.replaceChildren();for(const f of fields.filter(x=>x.section===section)){const w=el("div","field");const l=el("label","",f.label);l.htmlFor=f.key;w.append(l);let i;if(f.type==="select"){i=document.createElement("select");f.opts.forEach(v=>{const o=document.createElement("option");o.value=v;o.textContent=v;i.append(o)})}else{i=document.createElement("input");i.type=f.type;i.autocomplete="new-password";if(f.type==="number"){i.min="1";i.max="65535"}}i.id=f.key;i.value=data[f.key]||"";if(f.type==="password"){const row=el("div","secretrow");row.append(i);const show=el("button","btn","Show");show.type="button";show.onclick=()=>{i.type=i.type==="password"?"text":"password";show.textContent=i.type==="password"?"Show":"Hide"};const gen=el("button","btn","Generate");gen.type="button";gen.onclick=()=>{const a=new Uint8Array(36);crypto.getRandomValues(a);i.value=Array.from(a,b=>"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-".charAt(b%64)).join("")};row.append(show,gen);w.append(row)}else w.append(i);if(f.help)w.append(el("small","",f.help));if(f.service)w.append(el("small","", "Running service port · "+f.service+" will be recreated on save"));root.append(w)}}document.getElementById("bindInfo").textContent="Bind "+(data.TOOLKIT_DASHBOARD_BIND||"0.0.0.0")+":"+(data.TOOLKIT_DASHBOARD_PORT||"8765")}
async function loadConfig(){try{renderConfig(await req("/api/config"))}catch(e){toast("Could not load settings: "+e.message)}}
document.getElementById("reloadConfig").onclick=loadConfig;
document.getElementById("configForm").onsubmit=async e=>{e.preventDefault();const data={};fields.forEach(f=>data[f.key]=document.getElementById(f.key).value);const b=document.getElementById("saveBtn");b.disabled=true;b.textContent="Saving & applying…";try{const r=await req("/api/config",data);toast(r.message);renderConfig(data);await refresh()}catch(err){toast("Configuration update failed: "+err.message)}finally{b.disabled=false;b.textContent="Save & apply changes"}};
async function action(kind,target,b){b.disabled=true;try{const r=await req("/api/action",{kind,target});toast(r.message);await refresh()}catch(e){toast(e.message)}finally{b.disabled=false}}
function card(s){const c=el("article","card"),top=el("div","actions");const title=el("div");title.append(el("div","name",s.label),el("div","serviceid",s.id));top.append(title,el("span","dot "+(s.running?"up":"")));c.append(top);c.append(el("div","status",s.status));const a=el("div","actions");[["start","▶ Start","primary"],["stop","■ Stop","stop"]].forEach(([k,t,cl])=>{const b=el("button","btn "+cl,t);b.disabled=k==="start"?s.running:!s.running;b.onclick=()=>action(k,s.id,b);a.append(b)});c.append(a);return c}
function render(data,target,controls){const root=document.getElementById(target);root.replaceChildren();groups.forEach(([label,key])=>{const section=el("section","group"),bar=el("div","groupbar");bar.append(el("h3","",label));if(controls){const a=el("div","actions");[["start","Start group","primary"],["stop","Stop group","stop"]].forEach(([k,t,cl])=>{const b=el("button","btn "+cl,t);b.onclick=()=>action(k,"group:"+key,b);a.append(b)});bar.append(a)}section.append(bar);const grid=el("div","cards");const items=data.services.filter(s=>s.group===key);if(items.length)items.forEach(s=>grid.append(card(s)));else grid.append(el("div","empty","No services available"));section.append(grid);root.append(section)})}
async function refresh(){try{const d=await req("/api/status");document.getElementById("runningCount").textContent=d.running;document.getElementById("stoppedCount").textContent=d.total-d.running;document.getElementById("totalCount").textContent=d.total;document.getElementById("engineState").textContent="Connected";render(d,"overviewGroups",true);render(d,"allServices",false)}catch(e){document.getElementById("engineState").textContent="Offline";toast("Docker status unavailable: "+e.message)}}
document.getElementById("refreshBtn").onclick=refresh;loadConfig().then(refresh);setInterval(refresh,15000);
</script></main></div></body></html>"""


def compose(*args, timeout=90):
    return subprocess.run(BASE + list(args), cwd=ROOT, text=True, capture_output=True, timeout=timeout)


def restart_dashboard_listener():
    time.sleep(1.2)
    if ACTIVE_SERVER is not None:
        ACTIVE_SERVER.shutdown()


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
                    if key in SECRET_KEYS and value == "":
                        # Blank password fields mean keep the current secret unchanged.
                        continue
                    if key in SECRET_KEYS and (len(value) < 16 or len(value) > 128 or
                                               any(ord(ch) < 33 or ord(ch) > 126 for ch in value)):
                        return self.send(400, {"error": key + " must be 16-128 printable characters with no spaces"})
                    if key.endswith("_IMAGE") and (not value or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@-]*", value)):
                        return self.send(400, {"error": key + " must be a valid image name and tag"})
                    if "\n" in value or "\r" in value or "\x00" in value:
                        return self.send(400, {"error": "Newlines and control characters are not allowed in settings"})
                    values[key] = value
                configured_ports = [values.get(key, "") for key in PORT_KEYS]
                if len(configured_ports) != len(set(configured_ports)):
                    return self.send(400, {"error": "Each dashboard and service port must be unique"})
                previous = parse_env(ENV_FILE)
                write_env(values)
                for env_key, env_value in values.items():
                    os.environ[env_key] = env_value
                notes = []
                running = running_services()
                port_services = {
                    "JENKINS_HTTP_PORT": ["jenkins"], "SONAR_PORT": ["sonarqube"],
                    "NEXUS_PORT": ["nexus"], "GRAFANA_PORT": ["grafana"],
                    "PROMETHEUS_PORT": ["prometheus"], "ALERTMANAGER_PORT": ["alertmanager"],
                    "VAULT_PORT": ["vault"], "KIBANA_PORT": ["kibana"],
                    "ELASTIC_PORT": ["elasticsearch"], "LOKI_PORT": ["loki"],
                    "NODE_EXPORTER_PORT": ["node-exporter"], "CADVISOR_PORT": ["cadvisor"],
                    "BLACKBOX_PORT": ["blackbox-exporter"], "ALLOY_PORT": ["alloy"],
                }
                changed_services = set()
                if values.get("BIND_IP") != previous.get("BIND_IP"):
                    changed_services.update(running.intersection({"jenkins", "sonarqube", "nexus", "grafana",
                        "prometheus", "alertmanager", "vault", "kibana", "elasticsearch", "loki",
                        "node-exporter", "cadvisor", "blackbox-exporter", "alloy"}))
                for env_key, service_names in port_services.items():
                    if values.get(env_key) != previous.get(env_key):
                        changed_services.update(running.intersection(service_names))
                for service_name in sorted(changed_services):
                    profile = SERVICES[service_name][0]
                    applied = compose("--profile", profile, "up", "-d", "--force-recreate", service_name, timeout=600)
                    if applied.returncode:
                        notes.append("Port/bind apply failed for " + service_name + ": " +
                                     (applied.stderr or applied.stdout)[-650:])
                    else:
                        notes.append(service_name + " recreated with the updated port/bind mapping.")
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
                dashboard_changed = (values.get("TOOLKIT_DASHBOARD_BIND") != previous.get("TOOLKIT_DASHBOARD_BIND") or
                                     values.get("TOOLKIT_DASHBOARD_PORT") != previous.get("TOOLKIT_DASHBOARD_PORT"))
                message = "Configuration saved. "
                if changed_services:
                    message += "Applied changes to running services: " + ", ".join(sorted(changed_services)) + ". "
                if dashboard_changed:
                    notes.append("Dashboard listener is restarting on the new bind address/port. Reopen the page at the updated address if needed.")
                if not changed_services and not notes:
                    message += "No running service required recreation. New settings will apply on next start."
                if notes:
                    message += " " + " ".join(notes)
                response = self.send(200, {"message": message})
                if dashboard_changed:
                    Thread(target=restart_dashboard_listener, daemon=True).start()
                return response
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
            # A runtime Docker/Compose failure must not make a successful .env save look lost.
            if self.path == "/api/config":
                try:
                    persisted = parse_env(ENV_FILE)
                    requested = json.loads(data and json.dumps(data))
                    saved_keys = [key for key, value in requested.items()
                                  if isinstance(value, str) and value.strip() and persisted.get(key) == value.strip()]
                    if saved_keys:
                        return self.send(200, {
                            "message": "Settings saved and verified in .env (" + str(len(saved_keys)) +
                                       " fields). Runtime apply reported an issue: " + str(exc) +
                                       ". Review Docker status/logs; saved values will be used on next start."
                        })
                except Exception:
                    pass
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
    print("Restrict the EC2 Security Group to your own public IP.")
    while True:
        current = parse_env(ENV_FILE)
        BIND = current.get("TOOLKIT_DASHBOARD_BIND", "0.0.0.0")
        PORT = int(current.get("TOOLKIT_DASHBOARD_PORT", "8765"))
        try:
            ACTIVE_SERVER = ThreadingHTTPServer((BIND, PORT), Handler)
        except OSError as exc:
            print("Dashboard listener could not bind to " + BIND + ":" + str(PORT) + ": " + str(exc))
            raise
        print("Toolkit dashboard listening on http://" + BIND + ":" + str(PORT))
        ACTIVE_SERVER.serve_forever()
        ACTIVE_SERVER.server_close()
        ACTIVE_SERVER = None
        print("Dashboard listener stopped; applying saved listener configuration...")

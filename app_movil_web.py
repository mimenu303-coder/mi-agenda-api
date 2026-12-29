"""
BAR SAP — App Web Móvil (Flask + Neon PostgreSQL)
CORRECCIONES:
  [F1] Dual-driver: psycopg2 (escritorio) / pg8000 (Android, puro Python)
  [F2] / → index.html (portal); /bar-sap → HTML_TEMPLATE (app móvil)
  [F3] index.html cargado en memoria (evita send_from_directory)
  [F4] handle_db_errors genérico (compatible con ambos drivers)
  [F5] /bar-sap?vista=agenda|galeria auto-navega
  [F6] app.run() con threaded=True
"""
import datetime, os, ssl
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, jsonify, render_template_string, request, redirect

# [F1] Import dual
try:
    import psycopg2
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False
try:
    import pg8000.dbapi as pg8000_dbapi
    HAS_PG8000 = True
except ImportError:
    HAS_PG8000 = False

if not HAS_PSYCOPG2 and not HAS_PG8000:
    raise ImportError("Instala psycopg2-binary (escritorio) o pg8000 (Android)")

app = Flask(__name__)

RAW_DATABASE_URL = os.environ.get("DATABASE_URL",
    "postgresql://neondb_owner:npg_5aHTnMtDIE9L@ep-dark-silence-b6qgi4e0-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require")

def normalizar_url_neon(url):
    limpia = (url or "").strip()
    for p in ("&channel_binding=require", "?channel_binding=require", "channel_binding=require"):
        limpia = limpia.replace(p, "")
    if limpia and "sslmode=require" not in limpia:
        limpia += ("&" if "?" in limpia else "?") + "sslmode=require"
    return limpia

DATABASE_URL = normalizar_url_neon(RAW_DATABASE_URL)

def _parsear_url_db(url):
    p = urlparse(url)
    return {"user": p.username or "", "password": p.password or "",
            "host": p.hostname or "", "port": p.port or 5432,
            "database": (p.path or "").lstrip("/") or "neondb"}

def conectar_bd():
    if HAS_PSYCOPG2:
        return psycopg2.connect(DATABASE_URL, sslmode="require", connect_timeout=10)
    info = _parsear_url_db(DATABASE_URL)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return pg8000_dbapi.connect(user=info["user"], password=info["password"],
                                host=info["host"], port=info["port"],
                                database=info["database"], ssl_context=ctx, timeout=15)

def handle_db_errors(fn):
    @wraps(fn)
    def wrapper(*a, **k):
        try: return fn(*a, **k)
        except Exception as e:
            n = type(e).__name__
            if "Integrity" in n or "Unique" in n:
                return jsonify({"ok": False, "error": f"Registro duplicado: {e}"}), 409
            return jsonify({"ok": False, "error": str(e)}), 500
    return wrapper

# [F3] index.html en memoria
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(BASE_DIR, "index.html"), "r", encoding="utf-8") as _f:
        INDEX_HTML = _f.read()
    HAS_INDEX = True
except (FileNotFoundError, OSError):
    INDEX_HTML = None
    HAS_INDEX = False

def normalizar_imagen_src(v):
    if not v: return ""
    t = str(v).strip()
    if not t: return ""
    if t.lower().startswith("data:image") or t.startswith(("http://", "https://", "/")):
        return t
    if len(t) > 140 and "/" not in t and "\\" not in t:
        return f"data:image/jpeg;base64,{t}"
    return f"/static/{t.lstrip('./')}"

# [F2] Rutas
@app.route("/")
def menu_alefdoor():
    if HAS_INDEX:
        return INDEX_HTML, 200, {"Content-Type": "text/html; charset=utf-8"}
    return redirect("/bar-sap")

@app.route("/bar-sap")
def bar_sap():
    vista = (request.args.get("vista") or "").lower().strip()
    html = HTML_TEMPLATE
    if vista == "agenda":
        html = html.replace("mostrarInicio();", "mostrarInformeAgenda();", 1)
    elif vista == "galeria":
        html = html.replace("mostrarInicio();", "mostrarGaleria();", 1)
    return render_template_string(html)

# ═══════════════════════════════════════════════════════════════════════
# HTML_TEMPLATE (idéntico al original, completo)
# ═══════════════════════════════════════════════════════════════════════
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<meta name="theme-color" content="#070605" />
<title>BAR SAP — Móvil</title>
<style>
:root{--bg-main:#070605;--bg-surface:#0E0B09;--bg-card:#16120E;--bg-card-alt:#1E1813;--bg-input:#241D16;--fg-primary:#F8FAFC;--fg-secondary:#C7B9A5;--fg-muted:#948777;--accent:#F59E0B;--accent-bright:#FDE68A;--accent2:#D97706;--success:#22C55E;--warn:#FBBF24;--danger:#DC2626;--border:rgba(245,158,11,0.35)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;padding:0;background:radial-gradient(circle at top,#1b130b 0%,var(--bg-main) 65%);color:var(--fg-primary);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;min-height:100vh;display:flex;justify-content:center}
.app-shell{width:100%;max-width:460px;min-height:100vh;background:rgba(7,6,5,0.94);display:flex;flex-direction:column;border-left:1px solid rgba(217,119,6,0.16);border-right:1px solid rgba(217,119,6,0.16)}
.top-status{background:var(--bg-surface);padding:10px 14px;display:flex;justify-content:space-between;align-items:center;font-size:12px;border-bottom:1px solid rgba(217,119,6,0.22)}
.status-badge{font-weight:700;color:var(--fg-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:72%}
.status-badge.active{color:var(--success)}
.db-pill{background:var(--bg-card);color:var(--accent);border:1px solid var(--border);padding:3px 8px;border-radius:999px;font-size:10px;font-weight:800;letter-spacing:0.5px}
.screen-header{background:linear-gradient(180deg,rgba(28,22,16,0.98) 0%,var(--bg-card) 100%);padding:12px 14px;display:flex;align-items:center;justify-content:space-between;gap:8px;border-bottom:1px solid var(--border);position:sticky;top:0;z-index:20;backdrop-filter:blur(10px)}
.header-center{text-align:center;flex:1}
.header-title{margin:0;font-size:17px;font-weight:800;color:var(--accent-bright)}
.header-sub{margin:2px 0 0;font-size:11px;color:var(--fg-secondary)}
.btn-hdr{background:var(--bg-input);color:var(--accent-bright);border:1px solid var(--border);border-radius:10px;padding:7px 10px;font-size:12px;font-weight:700;cursor:pointer}
.btn-hdr.accent{background:var(--accent);color:#070605;border-color:var(--accent)}
.main-content{flex:1;padding:16px 14px 24px}
.hero-card{background:linear-gradient(145deg,rgba(26,20,14,0.96),rgba(14,11,9,0.98));border:1px solid var(--border);border-radius:18px;padding:22px 18px;text-align:center;box-shadow:0 12px 30px rgba(0,0,0,0.45);margin-bottom:18px}
.hero-logo{font-size:32px;font-weight:900;color:var(--accent-bright);letter-spacing:1px}
.hero-sub{margin-top:6px;font-size:12px;font-weight:800;color:var(--accent);letter-spacing:1.4px}
.hero-tagline{margin-top:6px;font-size:12px;font-style:italic;color:var(--fg-secondary)}
.client-pill{margin-top:14px;background:var(--bg-input);border:1px solid rgba(245,158,11,0.25);border-radius:12px;padding:9px 12px;font-size:12px;font-weight:700;color:var(--accent-bright)}
.menu-stack{display:flex;flex-direction:column;gap:12px}
.btn-main{width:100%;padding:15px 18px;border-radius:14px;font-size:15px;font-weight:800;border:1px solid var(--border);cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;transition:transform 0.08s ease}
.btn-main:active{transform:scale(0.985)}
.btn-primary{background:var(--accent);color:#070605;border-color:var(--accent)}
.btn-secondary{background:var(--accent2);color:#FFFFFF;border-color:var(--accent2)}
.btn-dark{background:var(--bg-card);color:var(--accent-bright)}
.filter-bar{background:var(--bg-surface);border:1px solid var(--border);border-radius:14px;padding:10px;margin-bottom:12px;display:flex;flex-direction:column;gap:8px}
.filter-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
select,input[type="text"],input[type="date"]{background:var(--bg-input);color:var(--fg-primary);border:1px solid var(--border);border-radius:10px;padding:8px 10px;font-size:13px;outline:none}
select:focus,input:focus{border-color:var(--accent-bright)}
.chip-btn{background:var(--bg-card);color:var(--accent-bright);border:1px solid var(--border);border-radius:9px;padding:6px 9px;font-size:11px;font-weight:700;cursor:pointer}
.chip-btn.warn{color:var(--warn)}
.chip-btn.active-toggle{background:var(--accent);color:#070605}
.check-inline{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--fg-secondary);font-weight:700;cursor:pointer}
.agenda-list{display:flex;flex-direction:column;gap:8px}
.emp-group-hdr{background:#2A1F12;color:var(--accent-bright);border:1px solid var(--border);border-radius:10px;padding:8px 12px;font-size:12px;font-weight:800;margin-top:4px}
.cita-card{background:#3B2808;color:#FDE68A;border:1px solid rgba(253,230,138,0.25);border-radius:12px;padding:10px 12px;display:flex;align-items:center;gap:10px;cursor:pointer}
.cita-card.alt{background:#4D340B;color:#FEF3C7}
.cita-card.atendida{background:#143622;color:#86EFAC;border-color:rgba(134,239,172,0.25)}
.cita-card.atendida.alt{background:#1B462D;color:#BBF7D0}
.check-box-btn{width:34px;height:34px;border-radius:9px;border:1px solid currentColor;background:rgba(0,0,0,0.25);color:inherit;font-size:18px;font-weight:900;display:flex;align-items:center;justify-content:center;flex-shrink:0;cursor:pointer}
.cita-body{flex:1;min-width:0}
.cita-top{display:flex;justify-content:space-between;align-items:center;font-size:13px;font-weight:800;gap:6px}
.cita-sub{font-size:11px;opacity:0.92;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cita-price{font-size:13px;font-weight:900;text-align:right;flex-shrink:0}
.slot-libre{background:var(--bg-card);color:var(--fg-secondary);border:1px dashed rgba(245,158,11,0.28);border-radius:11px;padding:9px 12px;display:flex;justify-content:space-between;align-items:center;font-size:12px;cursor:pointer}
.slot-libre.alt{background:var(--bg-card-alt)}
.slot-libre.agendar-otra{background:#261D12;color:var(--accent);border-style:solid;font-style:italic;font-weight:700}
.summary-box{margin-top:14px;background:var(--bg-card);border:1px solid var(--border);border-radius:14px;padding:12px 14px}
.summary-total{font-size:14px;font-weight:800;color:var(--accent-bright)}
.summary-sub{margin-top:4px;font-size:12px;font-style:italic;color:var(--warn)}
.gallery-stage{background:var(--bg-card);border:1px solid var(--border);border-radius:16px;overflow:hidden;display:flex;align-items:center;justify-content:center;min-height:310px;max-height:350px;cursor:pointer;position:relative}
.gallery-stage img{width:100%;height:320px;object-fit:cover;display:block}
.gallery-placeholder{padding:28px 16px;text-align:center;color:var(--fg-secondary);font-size:13px;font-weight:700}
.gallery-tag{text-align:center;margin-top:10px;font-size:13px;font-weight:800;color:var(--accent-bright)}
.gallery-status{text-align:center;margin-top:3px;font-size:12px;font-style:italic;color:var(--accent)}
.gallery-status.paused{color:var(--warn)}
.gallery-meta{text-align:center;margin-top:8px;padding:0 8px}
.gallery-title{font-size:14px;font-weight:800;color:var(--fg-primary)}
.gallery-desc{margin-top:4px;font-size:12px;color:var(--fg-secondary);line-height:1.35}
.gallery-nav{margin-top:14px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.nav-arrow{background:var(--bg-card);color:var(--accent-bright);border:1px solid var(--border);border-radius:12px;width:56px;height:44px;font-size:18px;font-weight:900;cursor:pointer}
.nav-counter{font-size:14px;font-weight:800;color:var(--fg-secondary)}
.modal-backdrop{position:fixed;inset:0;background:rgba(0,0,0,0.78);display:none;align-items:center;justify-content:center;padding:14px;z-index:60;backdrop-filter:blur(4px)}
#modal-agendar{z-index:65}#modal-modificar{z-index:65}#modal-registro{z-index:80}
.modal-backdrop.open{display:flex}
.modal-card{width:100%;max-width:410px;max-height:90vh;overflow-y:auto;background:var(--bg-card);border:1px solid var(--accent);border-radius:18px;padding:18px 16px;box-shadow:0 18px 45px rgba(0,0,0,0.7)}
.modal-title{margin:0 0 4px;font-size:17px;font-weight:800;color:var(--accent-bright);text-align:center}
.modal-sub{margin:0 0 14px;font-size:11px;color:var(--fg-secondary);text-align:center}
.field-group{margin-bottom:11px}
.field-label{display:block;font-size:12px;font-weight:700;color:var(--fg-secondary);margin-bottom:4px}
.field-row-hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}
.w-full{width:100%}
.tabs-bar{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:10px}
.tab-btn{padding:8px;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--fg-secondary);font-size:12px;font-weight:800;cursor:pointer}
.tab-btn.active{background:var(--accent);color:#070605;border-color:var(--accent)}
.modal-actions{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}
.btn-sm{flex:1;padding:10px 12px;border-radius:11px;border:1px solid var(--border);font-size:13px;font-weight:800;cursor:pointer}
.btn-danger{background:var(--danger);color:#FFFFFF;border-color:var(--danger)}
.loading-overlay{position:fixed;inset:0;background:rgba(7,6,5,0.72);display:none;align-items:center;justify-content:center;z-index:100;backdrop-filter:blur(2px)}
.loading-overlay.open{display:flex}
.loading-box{background:var(--bg-card);border:2px solid var(--accent2);border-radius:16px;padding:20px 24px;text-align:center;width:270px}
.spinner{width:40px;height:40px;border:4px solid rgba(245,158,11,0.25);border-top-color:var(--accent);border-radius:50%;margin:0 auto 10px;animation:spin 0.8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%) translateY(80px);background:var(--bg-card-alt);color:var(--accent-bright);border:1px solid var(--accent);padding:10px 16px;border-radius:12px;font-size:12px;font-weight:700;z-index:120;opacity:0;transition:all 0.25s ease;max-width:90%;text-align:center}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
</style>
</head>
<body>
<div class="app-shell">
  <div class="top-status">
    <div id="top-client-status" class="status-badge">● Invitado · Sin sesión activa</div>
    <div class="db-pill">NEON DB</div>
  </div>
  <div id="view-container" class="main-content"></div>
</div>
<div id="modal-registro" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-registro')">
  <div class="modal-card">
    <h3 class="modal-title">📝 Registro de Cliente</h3>
    <p class="modal-sub">Ventana emergente · Neon PostgreSQL</p>
    <div class="field-group"><label class="field-label">Número de celular *</label><input id="reg-celular" type="text" class="w-full" placeholder="Ej: 0414-0000000" /></div>
    <div class="field-group"><label class="field-label">Alias (opcional)</label><input id="reg-alias" type="text" class="w-full" placeholder="Ej: Pantera" /></div>
    <div class="field-group"><label class="field-label">Nombre y Apellido *</label><input id="reg-nombre" type="text" class="w-full" placeholder="Ej: Carlos Pérez" /></div>
    <div class="field-group"><label class="field-label">Día de Cumpleaños</label><input id="reg-cumple" type="text" class="w-full" placeholder="15 de Mayo" /></div>
    <div class="modal-actions"><button class="btn-sm btn-primary" onclick="guardarRegistro()">✅ CREAR CUENTA</button><button class="btn-sm btn-dark" onclick="cerrarModal('modal-registro')">Cancelar</button></div>
  </div>
</div>
<div id="modal-agendar" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-agendar')">
  <div class="modal-card">
    <h3 id="ag-titulo" class="modal-title">📅 Agendar Cita</h3>
    <p class="modal-sub">Selecciona cliente y servicio</p>
    <div class="field-group">
      <div class="field-row-hdr"><label class="field-label" style="margin:0">Cliente *</label><button class="chip-btn" type="button" onclick="abrirRegistroDesdeAgenda()">+ Nuevo cliente</button></div>
      <select id="ag-cliente" class="w-full"></select>
    </div>
    <div class="tabs-bar">
      <button id="tab-area" class="tab-btn active" type="button" onclick="cambiarTabAgenda('AREA')">Por Área</button>
      <button id="tab-emp" class="tab-btn" type="button" onclick="cambiarTabAgenda('EMP')">Por Empleado</button>
    </div>
    <div id="panel-por-area">
      <div class="field-group"><label class="field-label">Área:</label><select id="ag-area" class="w-full" onchange="cargarServiciosPorArea()"></select></div>
      <div class="field-group"><label class="field-label">Servicio:</label><select id="ag-serv-area" class="w-full"></select></div>
    </div>
    <div id="panel-por-emp" style="display:none">
      <div class="field-group"><label class="field-label">Empleado:</label><select id="ag-emp" class="w-full" onchange="cargarServiciosPorEmpleado()"></select></div>
      <div class="field-group"><label class="field-label">Servicio:</label><select id="ag-serv-emp" class="w-full"></select></div>
    </div>
    <div class="modal-actions"><button class="btn-sm btn-primary" onclick="confirmarAgendar()">✅ AGENDAR CITA</button><button class="btn-sm btn-dark" onclick="cerrarModal('modal-agendar')">Cancelar</button></div>
  </div>
</div>
<div id="modal-modificar" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-modificar')">
  <div class="modal-card">
    <h3 id="mod-cliente" class="modal-title">👤 Cliente</h3>
    <p id="mod-celular" class="modal-sub">📱 Celular</p>
    <div class="field-group"><label class="field-label">Fecha (AAAA-MM-DD):</label><input id="mod-fecha" type="date" class="w-full" /></div>
    <div class="field-group"><label class="field-label">Hora (HH:MM):</label><input id="mod-hora" type="text" class="w-full" /></div>
    <div class="field-group"><label class="field-label">Servicio:</label><select id="mod-serv" class="w-full" onchange="onChangeModServicio()"></select></div>
    <div class="field-group"><label class="field-label">Empleado:</label><select id="mod-emp" class="w-full"></select></div>
    <div class="field-group"><label class="field-label">Precio ($):</label><input id="mod-precio" type="text" class="w-full" /></div>
    <div class="field-group"><label class="check-inline"><input id="mod-atendida" type="checkbox" /><span>☑ Marcar como ATENDIDA</span></label></div>
    <div class="modal-actions"><button class="btn-sm btn-primary" onclick="guardarModificacion()">💾 Guardar</button><button class="btn-sm btn-danger" onclick="eliminarCita()">🗑 Eliminar</button><button class="btn-sm btn-dark" onclick="cerrarModal('modal-modificar')">✖</button></div>
  </div>
</div>
<div id="loading-overlay" class="loading-overlay">
  <div class="loading-box"><div class="spinner"></div><div id="loading-msg" style="font-size:13px;font-weight:800;color:var(--accent-bright)">Trabajando...</div><div style="font-size:11px;color:var(--fg-secondary);margin-top:4px;font-style:italic">Por favor espera...</div></div>
</div>
<div id="toast" class="toast"></div>
<script>
const state={screen:'inicio',clienteActual:null,ordenInforme:'HORA',soloAtendidas:false,verPrecios:true,fechaInforme:'',galleryItems:[],galIdx:0,viewIdx:0,paused:false,timerCarrusel:null,agendarFecha:'',agendarHora:'',agendarModo:'AREA',modCitaId:null,modServiciosCache:[],modEmpActual:null};
function setLoading(s,m='Trabajando...'){const e=document.getElementById('loading-overlay');document.getElementById('loading-msg').textContent=m;e.classList.toggle('open',!!s)}
function showToast(m){const t=document.getElementById('toast');t.textContent=m;t.classList.add('show');clearTimeout(t._hid);t._hid=setTimeout(()=>t.classList.remove('show'),2600)}
async function api(u,o={},lm=null){if(lm)setLoading(true,lm);try{const r=await fetch(u,o);const d=await r.json();if(!r.ok||d.ok===false)throw new Error(d.error||'Error');return d}finally{if(lm)setLoading(false)}}
function actualizarBarraCliente(){const b=document.getElementById('top-client-status');if(state.clienteActual){b.textContent=`● Cliente: ${state.clienteActual.nombre}`;b.classList.add('active')}else{b.textContent='● Invitado · Sin sesión activa';b.classList.remove('active')}}
function limpiarTemporizadores(){if(state.timerCarrusel){clearTimeout(state.timerCarrusel);state.timerCarrusel=null}}
function abrirModal(id){document.getElementById(id).classList.add('open')}
function cerrarModal(id){document.getElementById(id).classList.remove('open')}
function mostrarInicio(){limpiarTemporizadores();state.screen='inicio';actualizarBarraCliente();const cb=state.clienteActual?`<div class="client-pill">👤 ${esc(state.clienteActual.nombre)} · 📱 ${esc(state.clienteActual.celular)}</div>`:'';document.getElementById('view-container').innerHTML=`<div class="hero-card"><div class="hero-logo">✂ BAR SAP</div><div class="hero-sub">BARBERÍA · SPA · PELUQUERÍA</div><div class="hero-tagline">Estilo Dark-Amber Glass · Agenda & Revista</div>${cb}</div><div class="menu-stack"><button class="btn-main btn-primary" onclick="abrirRegistro()">📝 REGISTRARSE</button><button class="btn-main btn-secondary" onclick="mostrarInformeAgenda()">📋 INFORME DE AGENDA</button><button class="btn-main btn-dark" onclick="mostrarGaleria()">🖼 GALERÍA / REVISTA</button></div>`}
function abrirRegistro(){['reg-celular','reg-alias','reg-nombre','reg-cumple'].forEach(id=>document.getElementById(id).value='');const r=document.getElementById('modal-registro');if(r&&r.parentElement===document.body){document.body.appendChild(r)}abrirModal('modal-registro');setTimeout(()=>document.getElementById('reg-celular').focus(),80)}
async function guardarRegistro(){const celular=document.getElementById('reg-celular').value.trim(),alias=document.getElementById('reg-alias').value.trim(),nombre=document.getElementById('reg-nombre').value.trim(),cumple=document.getElementById('reg-cumple').value.trim();if(!celular){showToast('Debes ingresar celular');return}if(!nombre){showToast('Debes ingresar nombre');return}try{const d=await api('/api/clientes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({celular,alias,nombre,cumple})},'Guardando...');state.clienteActual=d.cliente;cerrarModal('modal-registro');actualizarBarraCliente();showToast(`¡Bienvenido, ${d.cliente.nombre}!`);if(state.screen==='inicio')mostrarInicio();if(document.getElementById('modal-agendar').classList.contains('open'))await poblarSelectClientesAgendar(d.cliente.id)}catch(e){showToast(e.message)}}
async function mostrarGaleria(){limpiarTemporizadores();state.screen='galeria';state.paused=false;document.getElementById('view-container').innerHTML=`<div class="screen-header"><button class="btn-hdr" onclick="mostrarInicio()">← Volver</button><div class="header-center"><h2 class="header-title">🖼 Galería / Revista</h2><p class="header-sub">Toca la imagen para pausar</p></div><div style="width:62px"></div></div><div class="filter-bar" style="margin-top:12px"><div class="filter-row"><label style="font-size:12px;font-weight:700;color:var(--fg-secondary)">Servicio:</label><select id="gal-servicio" style="flex:1"></select><button class="chip-btn active-toggle" onclick="buscarGaleria()">🔍 Buscar</button></div></div><div id="gal-stage" class="gallery-stage" onclick="togglePausaGaleria()"><div class="gallery-placeholder">Cargando...</div></div><div id="gal-tag" class="gallery-tag"></div><div id="gal-status" class="gallery-status"></div><div class="gallery-meta"><div id="gal-titulo" class="gallery-title"></div><div id="gal-desc" class="gallery-desc"></div></div><div class="gallery-nav"><button class="nav-arrow" onclick="galAnterior()">◀</button><div id="gal-counter" class="nav-counter">0/0</div><button class="nav-arrow" onclick="galSiguiente()">▶</button></div>`;try{const d=await api('/api/galeria',{},'Cargando galería...');const s=document.getElementById('gal-servicio');s.innerHTML='<option value="">-- Ver Todos --</option>';(d.servicios||[]).forEach(x=>{const o=document.createElement('option');o.value=x.id_servicio;o.textContent=`${x.nom_servicio} [${x.estilo||'Estándar'}]`;s.appendChild(o)});cargarItemsGaleria(d.items||[])}catch(e){showToast(e.message)}}
async function buscarGaleria(){const i=document.getElementById('gal-servicio').value;const qs=i?`?id_servicio=${encodeURIComponent(i)}`:'';try{const d=await api(`/api/galeria${qs}`,{},'Consultando...');state.paused=false;cargarItemsGaleria(d.items||[])}catch(e){showToast(e.message)}}
function cargarItemsGaleria(items){limpiarTemporizadores();state.galleryItems=items;state.galIdx=0;state.viewIdx=0;renderGaleriaActual()}
function vistasDelItem(it){return[{src:it.frente,label:'1. FRENTE'},{src:it.lado,label:'2. LADO / PERFIL'},{src:it.atras,label:'3. ATRÁS / POSTERIOR'}]}
function renderGaleriaActual(){limpiarTemporizadores();const s=document.getElementById('gal-stage');if(!s)return;if(!state.galleryItems.length){s.innerHTML='<div class="gallery-placeholder">[ Sin registros ]</div>';document.getElementById('gal-tag').textContent='';document.getElementById('gal-status').textContent='';document.getElementById('gal-titulo').textContent='';document.getElementById('gal-desc').textContent='';document.getElementById('gal-counter').textContent='0/0';return}const it=state.galleryItems[state.galIdx];const vs=vistasDelItem(it);const v=vs[state.viewIdx%vs.length];document.getElementById('gal-titulo').textContent=it.nom_servicio;document.getElementById('gal-desc').textContent=`Estilo: ${it.estilo||'—'} | Fecha: ${it.fecha||'—'}\n${it.descripcion||'—'}`;document.getElementById('gal-counter').textContent=`${state.galIdx+1}/${state.galleryItems.length}`;document.getElementById('gal-tag').textContent=`— ${v.label} —`;const st=document.getElementById('gal-status');if(state.paused){st.textContent='⏸ PAUSADO';st.classList.add('paused')}else{st.textContent='▶ REPRODUCIENDO';st.classList.remove('paused')}if(v.src){s.innerHTML=`<img src="${v.src}" alt="${esc(v.label)}" />`}else{s.innerHTML='<div class="gallery-placeholder">[ Sin Toma ]</div>'}if(!state.paused){state.timerCarrusel=setTimeout(()=>{state.viewIdx=(state.viewIdx+1)%vs.length;renderGaleriaActual()},3000)}}
function togglePausaGaleria(){if(!state.galleryItems.length)return;state.paused=!state.paused;renderGaleriaActual()}
function galAnterior(){if(!state.galleryItems.length)return;state.galIdx=(state.galIdx-1+state.galleryItems.length)%state.galleryItems.length;state.viewIdx=0;renderGaleriaActual()}
function galSiguiente(){if(!state.galleryItems.length)return;state.galIdx=(state.galIdx+1)%state.galleryItems.length;state.viewIdx=0;renderGaleriaActual()}
function fechasProximosDias(n=5){const a=[];const b=new Date();for(let i=0;i<n;i++){const d=new Date(b);d.setDate(b.getDate()+i);a.push(d.toISOString().slice(0,10))}return a}
async function mostrarInformeAgenda(){limpiarTemporizadores();state.screen='agenda';const dias=fechasProximosDias(5);if(!state.fechaInforme||!dias.includes(state.fechaInforme))state.fechaInforme=dias[0];document.getElementById('view-container').innerHTML=`<div class="screen-header"><button class="btn-hdr" onclick="mostrarInicio()">← Volver</button><div class="header-center"><h2 class="header-title">📋 Informe de Agenda</h2><p class="header-sub">Toca cita para editar</p></div><button class="btn-hdr accent" onclick="abrirRegistro()">📝 Registrar</button></div><div class="filter-bar" style="margin-top:12px"><div class="filter-row"><label style="font-size:12px;font-weight:700;color:var(--fg-secondary)">Fecha:</label><select id="inf-fecha" onchange="onChangeFechaInforme()">${dias.map(d=>`<option value="${d}" ${d===state.fechaInforme?'selected':''}>${d}</option>`).join('')}</select><label class="check-inline"><input id="inf-precios" type="checkbox" ${state.verPrecios?'checked':''} onchange="onTogglePrecios()" /><span>Precios</span></label><button class="chip-btn active-toggle" onclick="cargarInformeAgenda()">🔄</button></div><div class="filter-row"><button id="btn-orden-inf" class="chip-btn" onclick="toggleOrdenInforme()">🔀 ${state.ordenInforme}</button><button id="btn-atend-inf" class="chip-btn warn ${state.soloAtendidas?'active-toggle':''}" onclick="toggleSoloAtendidas()">👁 ${state.soloAtendidas?'ATENDIDAS':'TODAS'}</button></div></div><div id="agenda-lista" class="agenda-list"></div><div class="summary-box"><div id="inf-total" class="summary-total">Calculando...</div><div id="inf-atendidas-resumen" class="summary-sub"></div></div>`;await cargarInformeAgenda()}
function onChangeFechaInforme(){state.fechaInforme=document.getElementById('inf-fecha').value;cargarInformeAgenda()}
function onTogglePrecios(){state.verPrecios=document.getElementById('inf-precios').checked;cargarInformeAgenda()}
function toggleOrdenInforme(){state.ordenInforme=state.ordenInforme==='HORA'?'EMPLEADO':'HORA';document.getElementById('btn-orden-inf').textContent=`🔀 ${state.ordenInforme}`;cargarInformeAgenda()}
function toggleSoloAtendidas(){state.soloAtendidas=!state.soloAtendidas;const b=document.getElementById('btn-atend-inf');b.textContent=`👁 ${state.soloAtendidas?'ATENDIDAS':'TODAS'}`;b.classList.toggle('active-toggle',state.soloAtendidas);cargarInformeAgenda()}
async function cargarInformeAgenda(){const f=state.fechaInforme;if(!f)return;try{const d=await api(`/api/agenda?fecha=${encodeURIComponent(f)}`,{},'Cargando agenda...');renderInformeAgenda(d)}catch(e){showToast(e.message)}}
function renderInformeAgenda(d){const c=document.getElementById('agenda-lista');if(!c)return;let rows=d.rows||[];if(state.soloAtendidas)rows=rows.filter(r=>(r.atendido||'NO').toUpperCase()==='SI');const fp=v=>state.verPrecios?`$${Number(v||0).toFixed(2)}`:'******';let html='';if(state.ordenInforme==='HORA'){const ph={};rows.forEach(r=>{(ph[r.hora]=ph[r.hora]||[]).push(r)});let rc=0,lc=0;for(let h=8;h<=20;h++){const hs=`${String(h).padStart(2,'0')}:00`;const cs=ph[hs]||[];if(cs.length){cs.forEach((r,i)=>{const at=(r.atendido||'NO').toUpperCase()==='SI';const ac=rc%2===1?'alt':'';const atc=at?'atendida':'';rc++;html+=`<div class="cita-card ${ac} ${atc}" onclick="abrirModificarCita(${r.id_ser_agen})"><button class="check-box-btn" type="button" onclick="event.stopPropagation();toggleAtendida(${r.id_ser_agen})">${at?'☑':'☐'}</button><div class="cita-body"><div class="cita-top"><span>${i===0?hs:'↳'} · RESERVADO</span><span>${esc(r.nom_servicio)}</span></div><div class="cita-sub">👤 ${esc(r.cliente)} · ✂ ${esc(r.empleado)}</div></div><div class="cita-price">${fp(r.precio)}</div></div>`});html+=`<div class="slot-libre agendar-otra" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}','${hs}')"><span>↳ [ AGENDAR OTRA ]</span><span>${fp(0)}</span></div>`}else{const ac=lc%2===1?'alt':'';lc++;html+=`<div class="slot-libre ${ac}" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}','${hs}')"><span><strong>${hs}</strong> · [ DISPONIBLE ]</span><span>${fp(0)}</span></div>`}}}else{if(!rows.length){html='<div class="slot-libre"><span>SIN CITAS</span><span>--</span></div>'}else{const pe={};rows.forEach(r=>{(pe[r.empleado]=pe[r.empleado]||[]).push(r)});Object.keys(pe).sort().forEach(emp=>{const cs=pe[emp].sort((a,b)=>a.hora.localeCompare(b.hora));const an=cs.filter(c=>(c.atendido||'NO').toUpperCase()==='SI').length;html+=`<div class="emp-group-hdr">👤 ${esc(emp)} · ${cs.length} cita(s) · ${an} atendida(s)</div>`;cs.forEach((r,i)=>{const at=(r.atendido||'NO').toUpperCase()==='SI';const ac=i%2===1?'alt':'';const atc=at?'atendida':'';html+=`<div class="cita-card ${ac} ${atc}" onclick="abrirModificarCita(${r.id_ser_agen})"><button class="check-box-btn" type="button" onclick="event.stopPropagation();toggleAtendida(${r.id_ser_agen})">${at?'☑':'☐'}</button><div class="cita-body"><div class="cita-top"><span>${esc(r.hora)} · RESERVADO</span><span>${esc(r.nom_servicio)}</span></div><div class="cita-sub">👤 ${esc(r.cliente)}</div></div><div class="cita-price">${fp(r.precio)}</div></div>`})})}}c.innerHTML=html;const ar=rows.filter(r=>(r.atendido||'NO').toUpperCase()==='SI');const sa=ar.reduce((a,r)=>a+Number(r.precio||0),0);if(state.verPrecios){document.getElementById('inf-total').textContent=`Sumatoria Total: $${Number(d.total_suma||0).toFixed(2)}`;document.getElementById('inf-atendidas-resumen').textContent=`Atendidas: ${ar.length} | Ingresos: $${sa.toFixed(2)}`}else{document.getElementById('inf-total').textContent='Sumatoria Total: [OCULTO]';document.getElementById('inf-atendidas-resumen').textContent=`Atendidas: ${ar.length} | Ingresos: [OCULTO]`}}
async function toggleAtendida(id){try{await api(`/api/citas/${id}/toggle-atendida`,{method:'POST'},'Actualizando...');await cargarInformeAgenda()}catch(e){showToast(e.message)}}
async function abrirAgendarSlot(f,h){state.agendarFecha=f;state.agendarHora=h;state.agendarModo='AREA';cambiarTabAgenda('AREA');document.getElementById('ag-titulo').textContent=`📅 ${f} · 🕒 ${h}`;try{const d=await api('/api/catalogos-agenda',{},'Cargando...');await poblarSelectClientesAgendar(state.clienteActual?state.clienteActual.id:null,d.clientes);const sa=document.getElementById('ag-area');sa.innerHTML='<option value="">-- Área --</option>';(d.areas||[]).forEach(a=>{sa.innerHTML+=`<option value="${a.id_area}">${esc(a.label)}</option>`});document.getElementById('ag-serv-area').innerHTML='';const se=document.getElementById('ag-emp');se.innerHTML='<option value="">-- Empleado --</option>';(d.empleados||[]).forEach(e=>{se.innerHTML+=`<option value="${e.id_empleado}">${esc(e.label)}</option>`});document.getElementById('ag-serv-emp').innerHTML='';abrirModal('modal-agendar')}catch(e){showToast(e.message)}}
async function poblarSelectClientesAgendar(sid=null,lista=null){let l=lista;if(!l){const d=await api('/api/catalogos-agenda',{},'Cargando...');l=d.clientes||[]}const s=document.getElementById('ag-cliente');s.innerHTML='<option value="">-- Cliente --</option>';l.forEach(c=>{const o=document.createElement('option');o.value=c.id_cliente;o.textContent=c.label;if(sid&&Number(sid)===Number(c.id_cliente))o.selected=true;s.appendChild(o)})}
function abrirRegistroDesdeAgenda(){abrirRegistro()}
function cambiarTabAgenda(m){state.agendarModo=m;document.getElementById('tab-area').classList.toggle('active',m==='AREA');document.getElementById('tab-emp').classList.toggle('active',m==='EMP');document.getElementById('panel-por-area').style.display=m==='AREA'?'block':'none';document.getElementById('panel-por-emp').style.display=m==='EMP'?'block':'none'}
async function cargarServiciosPorArea(){const ia=document.getElementById('ag-area').value;const s=document.getElementById('ag-serv-area');s.innerHTML='';if(!ia)return;try{const d=await api(`/api/servicios?id_area=${encodeURIComponent(ia)}`);(d.servicios||[]).forEach(x=>{s.innerHTML+=`<option value="${x.id_servicio}">${esc(x.label)}</option>`})}catch(e){showToast(e.message)}}
async function cargarServiciosPorEmpleado(){const ie=document.getElementById('ag-emp').value;const s=document.getElementById('ag-serv-emp');s.innerHTML='';if(!ie)return;try{const d=await api(`/api/servicios?id_empleado=${encodeURIComponent(ie)}`);(d.servicios||[]).forEach(x=>{s.innerHTML+=`<option value="${x.id_servicio}">${esc(x.label)}</option>`})}catch(e){showToast(e.message)}}
async function confirmarAgendar(){const ic=document.getElementById('ag-cliente').value;if(!ic){showToast('Selecciona cliente');return}let isv='',ie=null;if(state.agendarModo==='AREA'){isv=document.getElementById('ag-serv-area').value;if(!isv){showToast('Selecciona área y servicio');return}}else{ie=document.getElementById('ag-emp').value;isv=document.getElementById('ag-serv-emp').value;if(!ie||!isv){showToast('Selecciona empleado y servicio');return}}try{const d=await api('/api/agenda',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id_cliente:Number(ic),fecha:state.agendarFecha,hora:state.agendarHora,id_servicio:Number(isv),id_empleado:ie?Number(ie):null})},'Agendando...');cerrarModal('modal-agendar');showToast(d.message||'Cita agendada');await cargarInformeAgenda()}catch(e){showToast(e.message)}}
async function abrirModificarCita(id){state.modCitaId=id;try{const d=await api(`/api/citas/${id}`,{},'Cargando cita...');const c=d.cita;state.modServiciosCache=d.servicios||[];state.modEmpActual=c.id_empleado;document.getElementById('mod-cliente').textContent=`👤 ${c.cliente}`;document.getElementById('mod-celular').textContent=`📱 ${c.celular}`;document.getElementById('mod-fecha').value=c.fecha_reserva;document.getElementById('mod-hora').value=c.hora;document.getElementById('mod-precio').value=Number(c.precio||0).toFixed(2);document.getElementById('mod-atendida').checked=(c.atendido||'NO').toUpperCase()==='SI';const ss=document.getElementById('mod-serv');ss.innerHTML='';state.modServiciosCache.forEach(s=>{const o=document.createElement('option');o.value=s.id_servicio;o.textContent=s.label;if(Number(s.id_servicio)===Number(c.id_servicio))o.selected=true;ss.appendChild(o)});await cargarEmpleadosMod(c.id_servicio,c.id_empleado);abrirModal('modal-modificar')}catch(e){showToast(e.message)}}
async function cargarEmpleadosMod(isv,pi=null){const se=document.getElementById('mod-emp');se.innerHTML='';if(!isv)return;const d=await api(`/api/empleados-servicio?id_servicio=${encodeURIComponent(isv)}`);(d.empleados||[]).forEach(e=>{const o=document.createElement('option');o.value=e.id_empleado;o.textContent=e.label;if(pi&&Number(e.id_empleado)===Number(pi))o.selected=true;se.appendChild(o)})}
async function onChangeModServicio(){const isv=Number(document.getElementById('mod-serv').value);const f=state.modServiciosCache.find(s=>Number(s.id_servicio)===isv);if(f)document.getElementById('mod-precio').value=Number(f.precio||0).toFixed(2);await cargarEmpleadosMod(isv,state.modEmpActual)}
async function guardarModificacion(){const f=document.getElementById('mod-fecha').value.trim(),h=document.getElementById('mod-hora').value.trim(),isv=Number(document.getElementById('mod-serv').value),ie=Number(document.getElementById('mod-emp').value),p=Number(document.getElementById('mod-precio').value),at=document.getElementById('mod-atendida').checked?'SI':'NO';if(!f||!h||!isv||!ie||Number.isNaN(p)){showToast('Completa los campos');return}try{const d=await api(`/api/citas/${state.modCitaId}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({fecha:f,hora:h,id_servicio:isv,id_empleado:ie,precio:p,atendido:at})},'Guardando...');cerrarModal('modal-modificar');showToast(d.message||'Cita modificada');await cargarInformeAgenda()}catch(e){showToast(e.message)}}
async function eliminarCita(){if(!confirm('¿Borrar esta cita?'))return;try{const d=await api(`/api/citas/${state.modCitaId}`,{method:'DELETE'},'Eliminando...');cerrarModal('modal-modificar');showToast(d.message||'Eliminada');await cargarInformeAgenda()}catch(e){showToast(e.message)}}
function esc(s){return String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')}
mostrarInicio();
</script>
</body>
</html>
"""

# ═══════════════════════════════════════════════════════════════════════
# API ROUTES
# ═══════════════════════════════════════════════════════════════════════
@app.route("/api/clientes", methods=["POST"])
@handle_db_errors
def crear_cliente():
    payload = request.get_json(force=True) or {}
    celular = (payload.get("celular") or "").strip()
    alias = (payload.get("alias") or "").strip()
    nombre = (payload.get("nombre") or "").strip()
    cumple = (payload.get("cumple") or "").strip()
    if not celular or not nombre:
        return jsonify({"ok": False, "error": "Celular y nombre obligatorios"}), 400
    nombre_final = f"{nombre} ({alias})" if alias else nombre
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO cliente (nro_celular, nombre_apellido, dia_cumpleanos) "
            "VALUES (%s, %s, %s) RETURNING id_cliente",
            (celular, nombre_final, cumple),
        )
        id_cli = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "cliente": {"id": id_cli, "celular": celular, "nombre": nombre_final}})

@app.route("/api/galeria", methods=["GET"])
@handle_db_errors
def obtener_galeria():
    id_serv = (request.args.get("id_servicio") or "").strip()
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2]} for r in cur.fetchall()]
        if id_serv:
            cur.execute("""SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                ORDER BY g.id_galeria DESC""", (int(id_serv),))
        else:
            cur.execute("""SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                WHERE UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                ORDER BY s.nom_servicio, g.id_galeria DESC""")
        items = [{"nom_servicio": r[0], "estilo": r[1], "frente": normalizar_imagen_src(r[2]),
                  "lado": normalizar_imagen_src(r[3]), "atras": normalizar_imagen_src(r[4]),
                  "descripcion": r[5], "fecha": str(r[6] or "")} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios, "items": items})

@app.route("/api/agenda", methods=["GET"])
@handle_db_errors
def obtener_agenda():
    fecha = (request.args.get("fecha") or "").strip() or datetime.date.today().strftime("%Y-%m-%d")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT sa.id_ser_agen, sa.hora, s.nom_servicio,
                   e.nombres || ' ' || e.apellidos, c.nombre_apellido, sa.precio,
                   e.id_empleado, sa.atendido
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            JOIN servicio s ON sa.id_servicio = s.id_servicio
            JOIN empleado e ON sa.id_empleado = e.id_empleado
            JOIN cliente c ON a.id_cliente = c.id_cliente
            WHERE a.fecha_reserva = %s
            ORDER BY sa.hora ASC, e.nombres ASC, e.apellidos ASC""", (fecha,))
        rows = [{"id_ser_agen": r[0], "hora": r[1], "nom_servicio": r[2], "empleado": r[3],
                 "cliente": r[4], "precio": float(r[5] or 0.0), "id_empleado": r[6],
                 "atendido": (r[7] or "NO").upper()} for r in cur.fetchall()]
        cur.execute("""SELECT SUM(sa.precio) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE a.fecha_reserva = %s""", (fecha,))
        total_suma = float(cur.fetchone()[0] or 0.0)
    finally:
        conn.close()
    return jsonify({"ok": True, "fecha": fecha, "rows": rows, "total_suma": total_suma})

@app.route("/api/catalogos-agenda", methods=["GET"])
@handle_db_errors
def catalogos_agenda():
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC")
        clientes = [{"id_cliente": r[0], "label": f"{r[1]} - {r[2]}"} for r in cur.fetchall()]
        cur.execute("""SELECT id_area, nom_area, nom_departamento FROM area
            WHERE UPPER(COALESCE(nom_area, '')) LIKE '%%OPERATIV%%'
               OR UPPER(COALESCE(nom_departamento, '')) LIKE '%%SERVICI%%'
            ORDER BY nom_area ASC, nom_departamento ASC""")
        areas = [{"id_area": r[0], "label": f"{r[1]} - {r[2] or 'General'}"} for r in cur.fetchall()]
        cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC")
        empleados = [{"id_empleado": r[0], "label": f"{r[1]} {r[2]}"} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "clientes": clientes, "areas": areas, "empleados": empleados})

@app.route("/api/servicios", methods=["GET"])
@handle_db_errors
def listar_servicios():
    id_area = request.args.get("id_area")
    id_emp = request.args.get("id_empleado")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        if id_area:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC", (int(id_area),))
        elif id_emp:
            cur.execute("""SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio
                FROM servicio s JOIN empleado_servicio es ON s.id_servicio = es.id_servicio
                WHERE es.id_empleado = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
                ORDER BY s.nom_servicio ASC""", (int(id_emp),))
        else:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": r[0], "precio": float(r[3] or 0.0),
                      "label": f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}"} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios})

@app.route("/api/empleados-servicio", methods=["GET"])
@handle_db_errors
def empleados_por_servicio():
    id_serv = request.args.get("id_servicio")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT e.id_empleado, e.nombres || ' ' || e.apellidos
            FROM empleado e JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
            WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
            ORDER BY e.nombres ASC""", (int(id_serv),))
        empleados = [{"id_empleado": r[0], "label": r[1]} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "empleados": empleados})

def _empleado_ocupado(cur, id_emp, fecha, hora, excluir=None):
    if excluir is not None:
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
              AND sa.id_ser_agen <> %s""", (id_emp, fecha, hora, excluir))
    else:
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s""",
                    (id_emp, fecha, hora))
    return cur.fetchone()[0] > 0

@app.route("/api/agenda", methods=["POST"])
@handle_db_errors
def crear_cita_agenda():
    payload = request.get_json(force=True) or {}
    id_cli = payload.get("id_cliente")
    fecha = (payload.get("fecha") or "").strip()
    hora = (payload.get("hora") or "").strip()
    id_serv = payload.get("id_servicio")
    id_emp = payload.get("id_empleado")
    if not id_cli or not fecha or not hora or not id_serv:
        return jsonify({"ok": False, "error": "Faltan datos"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s""", (int(id_cli), fecha))
        if cur.fetchone()[0] >= 3:
            return jsonify({"ok": False, "error": "Máximo 3 servicios/día"}), 400
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s""",
                    (int(id_cli), fecha, hora))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente ya tiene cita a esa hora"}), 400
        cur.execute("SELECT precio FROM servicio WHERE id_servicio = %s", (int(id_serv),))
        r = cur.fetchone()
        if not r:
            return jsonify({"ok": False, "error": "Servicio no encontrado"}), 404
        precio = float(r[0] or 0.0)
        emp_asignado = int(id_emp) if id_emp else None
        if emp_asignado is None:
            cur.execute("""SELECT e.id_empleado FROM empleado e
                JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'""",
                        (int(id_serv),))
            for cand in [r[0] for r in cur.fetchall()]:
                if not _empleado_ocupado(cur, cand, fecha, hora):
                    emp_asignado = cand
                    break
            if emp_asignado is None:
                return jsonify({"ok": False, "error": "No hay empleado disponible"}), 409
        else:
            if _empleado_ocupado(cur, emp_asignado, fecha, hora):
                return jsonify({"ok": False, "error": "Empleado ocupado"}), 409
        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("""SELECT id_agenda FROM agenda WHERE id_cliente = %s AND fecha_reserva = %s
            ORDER BY id_agenda DESC LIMIT 1""", (int(id_cli), fecha))
        ra = cur.fetchone()
        if ra:
            id_ag = ra[0]
            cur.execute("""INSERT INTO servicios_agendados
                (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                VALUES (%s, %s, %s, %s, %s, 'NO')""",
                        (id_ag, int(id_serv), emp_asignado, hora, precio))
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_ag,))
            sub = float(cur.fetchone()[0] or 0.0)
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (sub, id_ag))
        else:
            cur.execute("""INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina)
                VALUES (%s, %s, %s, %s, 0) RETURNING id_agenda""",
                        (int(id_cli), fs, fecha, precio))
            id_ag = cur.fetchone()[0]
            cur.execute("""INSERT INTO servicios_agendados
                (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                VALUES (%s, %s, %s, %s, %s, 'NO')""",
                        (id_ag, int(id_serv), emp_asignado, hora, precio))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": f"Cita agendada para las {hora}"})

@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
@handle_db_errors
def toggle_atendida(id_ser_agen):
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT atendido FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
        cur.execute("UPDATE servicios_agendados SET atendido = %s WHERE id_ser_agen = %s",
                    (nuevo, id_ser_agen))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "atendido": nuevo})

@app.route("/api/citas/<int:id_ser_agen>", methods=["GET"])
@handle_db_errors
def obtener_cita(id_ser_agen):
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT sa.id_agenda, sa.id_servicio, sa.id_empleado, sa.hora, sa.precio,
                   a.fecha_reserva, c.nombre_apellido, c.nro_celular, sa.atendido
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            JOIN cliente c ON a.id_cliente = c.id_cliente
            WHERE sa.id_ser_agen = %s""", (id_ser_agen,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": s[0], "precio": float(s[3] or 0.0),
                      "label": f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}"}
                     for s in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True,
                    "cita": {"id_ser_agen": id_ser_agen, "id_agenda": row[0], "id_servicio": row[1],
                             "id_empleado": row[2], "hora": row[3], "precio": float(row[4] or 0.0),
                             "fecha_reserva": str(row[5]), "cliente": row[6], "celular": row[7],
                             "atendido": (row[8] or "NO").upper()},
                    "servicios": servicios})

@app.route("/api/citas/<int:id_ser_agen>", methods=["PUT"])
@handle_db_errors
def actualizar_cita(id_ser_agen):
    payload = request.get_json(force=True) or {}
    nf = (payload.get("fecha") or "").strip()
    nh = (payload.get("hora") or "").strip()
    ns = payload.get("id_servicio")
    ne = payload.get("id_empleado")
    np_ = float(payload.get("precio", 0.0))
    na = "SI" if (payload.get("atendido") or "NO").upper() == "SI" else "NO"
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT sa.id_agenda, a.id_cliente, a.propina FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s""", (id_ser_agen,))
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        id_agenda, id_cli, propina = base
        if _empleado_ocupado(cur, int(ne), nf, nh, excluir=id_ser_agen):
            return jsonify({"ok": False, "error": "Empleado ocupado"}), 409
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s
              AND sa.id_ser_agen <> %s""", (id_cli, nf, nh, id_ser_agen))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente ya tiene cita a esa hora"}), 409
        cur.execute("""SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.id_servicio = %s
              AND sa.id_ser_agen <> %s""", (id_cli, nf, int(ns), id_ser_agen))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente duplica el servicio"}), 409
        cur.execute("""UPDATE servicios_agendados
            SET id_servicio = %s, id_empleado = %s, hora = %s, precio = %s, atendido = %s
            WHERE id_ser_agen = %s""", (int(ns), int(ne), nh, np_, na, id_ser_agen))
        cur.execute("UPDATE agenda SET fecha_reserva = %s WHERE id_agenda = %s", (nf, id_agenda))
        cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        sub = float(cur.fetchone()[0] or 0.0)
        cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s",
                    (sub + float(propina or 0.0), id_agenda))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Cita modificada"})

@app.route("/api/citas/<int:id_ser_agen>", methods=["DELETE"])
@handle_db_errors
def borrar_cita(id_ser_agen):
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT sa.id_agenda, a.propina FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s""", (id_ser_agen,))
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        id_agenda, propina = base
        cur.execute("DELETE FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        rest = cur.fetchone()[0]
        if rest == 0:
            cur.execute("DELETE FROM agenda WHERE id_agenda = %s", (id_agenda,))
        else:
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
            st = float(cur.fetchone()[0] or 0.0)
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s",
                        (st + float(propina or 0.0), id_agenda))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Cita eliminada"})

# [F6] Arranque con threaded=True
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)),
            debug=False, use_reloader=False, threaded=True)
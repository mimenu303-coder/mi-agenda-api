import datetime
import os
from functools import wraps
from flask import Flask, jsonify, render_template_string, request
import psycopg2

app = Flask(__name__)

from mantenimiento import mant_bp

app.secret_key = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-render")
app.register_blueprint(mant_bp)

# Lee DATABASE_URL desde las variables de entorno de Render/servidor.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - FUNCION: normalizar_url_neon
    - PROCESO: Limpia parámetros como channel_binding que ciertos drivers rechazan
      y verifica que la cadena incluya sslmode=require para conexión segura a Neon.
    - RESULTADO: Devuelve una URL de PostgreSQL lista para conectarse.
    """
    limpia = (url or "").strip()
    for param in ("&channel_binding=require", "?channel_binding=require", "channel_binding=require"):
        limpia = limpia.replace(param, "")
    if limpia and "sslmode=require" not in limpia:
        limpia += ("&" if "?" in limpia else "?") + "sslmode=require"
    return limpia


def conectar_bd():
    """
    - FUNCION: conectar_bd
    - PROCESO: Valida DATABASE_URL y abre una conexión cifrada hacia Neon PostgreSQL.
    - RESULTADO: Devuelve un objeto de conexión activo para ejecutar consultas SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


def handle_db_errors(fn):
    """
    - FUNCION: handle_db_errors
    - PROCESO: Envuelve una ruta de la API para capturar excepciones de base de datos,
      detectar duplicados (HTTP 409) y evitar caídas silenciosas del servidor.
    - RESULTADO: Si todo va bien retorna la respuesta original; si falla retorna JSON con error.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            nombre_error = type(exc).__name__
            if "Integrity" in nombre_error or "Unique" in nombre_error:
                return jsonify({"ok": False, "error": f"Registro duplicado: {exc}"}), 409
            return jsonify({"ok": False, "error": str(exc)}), 500
    return wrapper


def normalizar_imagen_src(valor):
    """
    - FUNCION: normalizar_imagen_src
    - PROCESO: Revisa si el campo de imagen ya es data-URI, URL o ruta; si es un
      base64 largo sin barras le antepone el prefijo JPEG; si es nombre de archivo
      lo envía a /static/.
    - RESULTADO: Devuelve una ruta o data URL válida para etiquetas <img>.
    """
    if not valor:
        return ""
    texto = str(valor).strip()
    if not texto:
        return ""
    if texto.lower().startswith("data:image") or texto.startswith(("http://", "https://", "/")):
        return texto
    if len(texto) > 140 and "/" not in texto and "\\" not in texto:
        return f"data:image/jpeg;base64,{texto}"
    return f"/static/{texto.lstrip('./')}"


def _empleado_ocupado(cur, id_emp: int, fecha: str, hora: str, excluir=None) -> bool:
    """
    - FUNCION: _empleado_ocupado
    - PROCESO: Consulta en servicios_agendados + agenda si el empleado ya tiene
      una cita en la misma fecha y hora (opcionalmente excluyendo una cita al editar).
    - RESULTADO: Devuelve True si está ocupado o False si está libre.
    """
    if excluir is not None:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
              AND sa.id_ser_agen <> %s
            """,
            (id_emp, fecha, hora, excluir),
        )
    else:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
            """,
            (id_emp, fecha, hora),
        )
    return cur.fetchone()[0] > 0


MENU_HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<meta name="theme-color" content="#070605" />
<title>BAR SAP — Menú Principal</title>
<style>
:root{
  --bg-main:#070605;--bg-surface:#0E0B09;--bg-card:#16120E;--bg-card-alt:#1E1813;--bg-input:#241D16;
  --fg-primary:#F8FAFC;--fg-secondary:#C7B9A5;--fg-muted:#948777;
  --accent:#F59E0B;--accent-bright:#FDE68A;--accent2:#D97706;
  --success:#22C55E;--warn:#FBBF24;--danger:#DC2626;--border:rgba(245,158,11,0.35);
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{
  margin:0;padding:0;min-height:100vh;display:flex;justify-content:center;
  background:radial-gradient(circle at top,#1b130b 0%,var(--bg-main) 65%);
  color:var(--fg-primary);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
}
.app-shell{
  width:100%;max-width:480px;min-height:100vh;background:rgba(7,6,5,0.95);
  display:flex;flex-direction:column;border-left:1px solid rgba(217,119,6,0.18);
  border-right:1px solid rgba(217,119,6,0.18);
}
.top-status{
  background:var(--bg-surface);padding:10px 14px;display:flex;justify-content:space-between;
  align-items:center;font-size:12px;border-bottom:1px solid rgba(217,119,6,0.25);
}
.status-badge{font-weight:700;color:var(--fg-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:74%}
.status-badge.active{color:var(--success)}
.db-pill{background:var(--bg-card);color:var(--accent);border:1px solid var(--border);padding:3px 9px;border-radius:999px;font-size:10px;font-weight:800}
.screen-header{
  background:linear-gradient(180deg,rgba(28,22,16,0.98) 0%,var(--bg-card) 100%);
  padding:12px 14px;display:flex;align-items:center;justify-content:space-between;gap:8px;
  border-bottom:1px solid var(--border);position:sticky;top:0;z-index:20;
}
.header-center{text-align:center;flex:1}
.header-title{margin:0;font-size:17px;font-weight:800;color:var(--accent-bright)}
.header-sub{margin:2px 0 0;font-size:11px;color:var(--fg-secondary)}
.btn-hdr{background:var(--bg-input);color:var(--accent-bright);border:1px solid var(--border);border-radius:10px;padding:7px 10px;font-size:12px;font-weight:700;cursor:pointer;text-decoration:none}
.btn-hdr.accent{background:var(--accent);color:#070605;border-color:var(--accent)}
.main-content{flex:1;padding:16px 14px 28px}

/* Menú destacado con foco en la Opción 2 */
.menu-banner{
  background:linear-gradient(145deg,rgba(26,20,14,0.96),rgba(14,11,9,0.98));
  border:1px solid var(--border);border-radius:18px;padding:16px;margin-bottom:16px;
}
.menu-grid{display:flex;flex-direction:column;gap:12px}
.menu-card{
  width:100%;text-align:left;border-radius:16px;padding:14px 16px;cursor:pointer;
  background:var(--bg-card);color:var(--fg-primary);border:1px solid var(--border);
  display:flex;align-items:center;justify-content:space-between;gap:12px;
  transition:transform 0.1s ease,border-color 0.15s ease,box-shadow 0.15s ease;
}
.menu-card:active{transform:scale(0.985)}
.menu-card.opt-1{border-color:rgba(245,158,11,0.45);background:#19140f}
.menu-card.opt-2{
  border:2px solid var(--accent-bright);
  background:linear-gradient(135deg,#3b2608 0%,#1f160a 100%);
  box-shadow:0 0 0 2px rgba(245,158,11,0.22),0 14px 30px rgba(245,158,11,0.22);
  padding:18px 18px;
}
.menu-card.opt-3{border-color:rgba(217,119,6,0.4);background:#14100d}
.menu-card.selected{outline:2px solid var(--success)}
.menu-num{
  display:inline-flex;align-items:center;justify-content:center;
  min-width:34px;height:34px;border-radius:10px;font-weight:900;font-size:15px;
  background:var(--bg-input);color:var(--accent-bright);border:1px solid var(--border);
}
.menu-card.opt-2 .menu-num{background:var(--accent);color:#070605;border-color:var(--accent-bright)}
.menu-title{font-size:15px;font-weight:900;color:var(--accent-bright)}
.menu-card.opt-2 .menu-title{font-size:17px;color:#FFFBEB}
.menu-desc{font-size:12px;color:var(--fg-secondary);margin-top:3px}
.foco-pill{
  background:var(--accent);color:#070605;font-size:10px;font-weight:900;
  padding:4px 8px;border-radius:999px;white-space:nowrap;
}

.filter-bar{background:var(--bg-surface);border:1px solid var(--border);border-radius:14px;padding:10px;margin-bottom:12px;display:flex;flex-direction:column;gap:8px}
.filter-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
select,input[type="text"],input[type="date"]{background:var(--bg-input);color:var(--fg-primary);border:1px solid var(--border);border-radius:10px;padding:8px 10px;font-size:13px;outline:none}
.chip-btn{background:var(--bg-card);color:var(--accent-bright);border:1px solid var(--border);border-radius:9px;padding:6px 10px;font-size:11px;font-weight:700;cursor:pointer}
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

.gallery-stage{background:var(--bg-card);border:1px solid var(--border);border-radius:16px;overflow:hidden;display:flex;align-items:center;justify-content:center;min-height:300px;max-height:340px;cursor:pointer}
.gallery-stage img{width:100%;height:310px;object-fit:cover;display:block}
.gallery-placeholder{padding:28px 16px;text-align:center;color:var(--fg-secondary);font-size:13px;font-weight:700}
.gallery-tag{text-align:center;margin-top:10px;font-size:13px;font-weight:800;color:var(--accent-bright)}
.gallery-status{text-align:center;margin-top:3px;font-size:12px;font-style:italic;color:var(--accent)}
.gallery-status.paused{color:var(--warn)}
.gallery-meta{text-align:center;margin-top:8px;padding:0 8px}
.gallery-title{font-size:14px;font-weight:800;color:var(--fg-primary)}
.gallery-desc{margin-top:4px;font-size:12px;color:var(--fg-secondary);white-space:pre-line}
.gallery-nav{margin-top:14px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.nav-arrow{background:var(--bg-card);color:var(--accent-bright);border:1px solid var(--border);border-radius:12px;width:56px;height:44px;font-size:18px;font-weight:900;cursor:pointer}
.nav-counter{font-size:14px;font-weight:800;color:var(--fg-secondary)}

.modal-backdrop{position:fixed;inset:0;background:rgba(0,0,0,0.78);display:none;align-items:center;justify-content:center;padding:14px;z-index:60}
#modal-agendar,#modal-modificar{z-index:65}#modal-registro{z-index:80}
.modal-backdrop.open{display:flex}
.modal-card{width:100%;max-width:410px;max-height:90vh;overflow-y:auto;background:var(--bg-card);border:1px solid var(--accent);border-radius:18px;padding:18px 16px}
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
.btn-primary{background:var(--accent);color:#070605;border-color:var(--accent)}
.btn-dark{background:var(--bg-surface);color:var(--accent-bright)}
.btn-danger{background:var(--danger);color:#FFFFFF;border-color:var(--danger)}
.toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%) translateY(80px);background:var(--bg-card-alt);color:var(--accent-bright);border:1px solid var(--accent);padding:10px 16px;border-radius:12px;font-size:12px;font-weight:700;z-index:120;opacity:0;transition:all 0.25s ease;max-width:90%;text-align:center}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}

.busy-overlay{position:fixed;inset:0;background:rgba(7,6,5,.76);display:none;align-items:center;justify-content:center;z-index:200;backdrop-filter:blur(2px)}
  .busy-overlay.open{display:flex}
  .busy-box{background:#16120e;border:2px solid #f59e0b;border-radius:16px;padding:20px 24px;text-align:center;min-width:250px;max-width:85vw}
  .busy-spinner{width:38px;height:38px;border:4px solid rgba(245,158,11,.25);border-top-color:#fde68a;border-radius:50%;margin:0 auto 10px;animation:busySpin .8s linear infinite}
  .busy-title{font-size:14px;font-weight:800;color:#fde68a}
  .busy-sub{font-size:11px;color:#c7b9a5;margin-top:4px}
  @keyframes busySpin{to{transform:rotate(360deg)}}


</style>
</head>
<body>

<div id="busy-overlay" class="busy-overlay" aria-live="polite">
  <div class="busy-box">
    <div class="busy-spinner"></div>
    <div id="busy-title" class="busy-title">En proceso...</div>
    <div id="busy-sub" class="busy-sub">Trabajando con Neon PostgreSQL</div>
  </div>
</div>

<div class="app-shell">
  <div class="top-status">
    <div id="top-client-status" class="status-badge">● Invitado · Sin sesión activa</div>
    <div class="db-pill">NEON DB</div>
  </div>
  <div id="view-container" class="main-content"></div>
</div>

<!-- Modal Opción 1: Registro -->
<div id="modal-registro" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-registro')">
  <div class="modal-card">
    <h3 class="modal-title">📝 Opción 1 · Registro de Cliente</h3>
    <p class="modal-sub">Guarda directo en Neon PostgreSQL</p>
    <div class="field-group"><label class="field-label">Celular *</label><input id="reg-celular" type="text" class="w-full" placeholder="Ej: 0414-0000000" /></div>
    <div class="field-group"><label class="field-label">Alias (opcional)</label><input id="reg-alias" type="text" class="w-full" placeholder="Ej: Pantera" /></div>
    <div class="field-group"><label class="field-label">Nombre y Apellido *</label><input id="reg-nombre" type="text" class="w-full" placeholder="Ej: Carlos Pérez" /></div>
    <div class="field-group"><label class="field-label">Cumpleaños</label><input id="reg-cumple" type="text" class="w-full" placeholder="15 de Mayo" /></div>
    <div class="modal-actions">
      <button class="btn-sm btn-primary" onclick="guardarRegistro()">✅ CREAR CUENTA</button>
      <button class="btn-sm btn-dark" onclick="cerrarModal('modal-registro')">Cancelar</button>
    </div>
  </div>
</div>

<!-- Modal Opción 2: Agendar por Área o por Empleado -->
<div id="modal-agendar" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-agendar')">
  <div class="modal-card">
    <h3 id="ag-titulo" class="modal-title">📅 Agendar Cita</h3>
    <p class="modal-sub">Elige por Área o por Empleado</p>
    <div class="field-group">
      <div class="field-row-hdr">
        <label class="field-label" style="margin:0">Cliente *</label>
        <button class="chip-btn" type="button" onclick="abrirRegistro()">+ Nuevo cliente</button>
      </div>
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
    <div class="modal-actions">
      <button class="btn-sm btn-primary" onclick="confirmarAgendar()">✅ AGENDAR CITA</button>
      <button class="btn-sm btn-dark" onclick="cerrarModal('modal-agendar')">Cancelar</button>
    </div>
  </div>
</div>

<!-- Modal Opción 2: Modificar / Eliminar Cita -->
<div id="modal-modificar" class="modal-backdrop" onclick="if(event.target===this)cerrarModal('modal-modificar')">
  <div class="modal-card">
    <h3 id="mod-cliente" class="modal-title">👤 Cliente</h3>
    <p id="mod-celular" class="modal-sub">📱 Celular</p>
    <div class="field-group"><label class="field-label">Fecha:</label><input id="mod-fecha" type="date" class="w-full" /></div>
    <div class="field-group"><label class="field-label">Hora:</label><input id="mod-hora" type="text" class="w-full" /></div>
    <div class="field-group"><label class="field-label">Servicio:</label><select id="mod-serv" class="w-full" onchange="onChangeModServicio()"></select></div>
    <div class="field-group"><label class="field-label">Empleado:</label><select id="mod-emp" class="w-full"></select></div>
    <div class="field-group"><label class="field-label">Precio ($):</label><input id="mod-precio" type="text" class="w-full" /></div>
    <div class="field-group"><label class="check-inline"><input id="mod-atendida" type="checkbox" /><span>Marcar como ATENDIDA</span></label></div>
    <div class="modal-actions">
      <button class="btn-sm btn-primary" onclick="guardarModificacion()">💾 Guardar</button>
      <button class="btn-sm btn-danger" onclick="eliminarCita()">🗑 Eliminar</button>
      <button class="btn-sm btn-dark" onclick="cerrarModal('modal-modificar')">✖</button>
    </div>
  </div>
</div>

<div id="toast" class="toast"></div>
<script>

let _busyCount = 0;

  function setOcupado(activo, mensaje = "En proceso...", detalle = "Trabajando con Neon PostgreSQL") {
    const el = document.getElementById("busy-overlay");
    if (!el) return;
    if (activo) {
      _busyCount++;
      document.getElementById("busy-title").textContent = mensaje;
      document.getElementById("busy-sub").textContent = detalle;
      el.classList.add("open");
    } else {
      _busyCount = Math.max(0, _busyCount - 1);
      if (_busyCount === 0) el.classList.remove("open");
    }
  }

  async function apiConAviso(url, opts = {}, mensaje = "En proceso...", detalle = "Conectando con el servidor...") {
    setOcupado(true, mensaje, detalle);
    try {
      const r = await fetch(url, opts);
      const d = await r.json();
      if (!r.ok || d.ok === false) throw new Error(d.error || "Error en la operación");
      return d;
    } finally {
      setOcupado(false);
    }
  }

const state = {
  focoMenu: 2, clienteActual: null, ordenInforme: 'HORA', soloAtendidas: false,
  verPrecios: true, fechaInforme: '', galleryItems: [], galIdx: 0, viewIdx: 0,
  paused: false, timerCarrusel: null, agendarFecha: '', agendarHora: '',
  agendarModo: 'AREA', modCitaId: null, modServiciosCache: [], modEmpActual: null
};

function esc(s){return String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function limpiarTimer(){if(state.timerCarrusel){clearTimeout(state.timerCarrusel);state.timerCarrusel=null}}
function abrirModal(id){document.getElementById(id).classList.add('open')}
function cerrarModal(id){document.getElementById(id).classList.remove('open')}
function showToast(m){const t=document.getElementById('toast');t.textContent=m;t.classList.add('show');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('show'),2600)}
function actualizarBarra(){const b=document.getElementById('top-client-status');if(state.clienteActual){b.textContent=`● Cliente: ${state.clienteActual.nombre}`;b.classList.add('active')}else{b.textContent='● Invitado · Sin sesión activa';b.classList.remove('active')}}
async function api(u,o={}){const r=await fetch(u,o);const d=await r.json();if(!r.ok||d.ok===false)throw new Error(d.error||'Error');return d}

/* Pantalla separada del menú (foco en Opción 2) */
function mostrarMenuPrincipal(){
  limpiarTimer(); actualizarBarra();
  const f = state.focoMenu;
  document.getElementById('view-container').innerHTML = `
    <div class="screen-header">
      <a class="btn-hdr" href="/">← Portal</a>
      <div class="header-center">
        <h2 class="header-title">✂ BAR SAP · Menú</h2>
        <p class="header-sub">Foco activo: Opción ${f} (movimiento de agenda)</p>
      </div>
      <span class="btn-hdr accent">MENÚ</span>
    </div>
    <div class="menu-banner" style="margin-top:14px">
      <div style="font-size:12px;color:var(--fg-secondary);margin-bottom:12px">
        Usa las teclas ↑/↓ o toca una opción para entrar a su pantalla.
      </div>
      <div class="menu-grid">
        <button class="menu-card opt-1 ${f===1?'selected':''}" onclick="state.focoMenu=1;abrirRegistro()">
          <div style="display:flex;gap:12px;align-items:center">
            <span class="menu-num">1</span>
            <div><div class="menu-title">REGISTRARSE</div><div class="menu-desc">Alta rápida de cliente en Neon</div></div>
          </div>
          <span>›</span>
        </button>

        <button class="menu-card opt-2 ${f===2?'selected':''}" onclick="state.focoMenu=2;mostrarInformeAgenda()">
          <div style="display:flex;gap:12px;align-items:center">
            <span class="menu-num">2</span>
            <div><div class="menu-title">INFORME DE AGENDA</div><div class="menu-desc">Movimiento diario, agendar por Área o Empleado, editar</div></div>
          </div>
          <span class="foco-pill">FOCO</span>
        </button>

        <button class="menu-card opt-3 ${f===3?'selected':''}" onclick="state.focoMenu=3;mostrarGaleria()">
          <div style="display:flex;gap:12px;align-items:center">
            <span class="menu-num">3</span>
            <div><div class="menu-title">GALERÍA / REVISTA</div><div class="menu-desc">Carrusel de 3 vistas por servicio</div></div>
          </div>
          <span>›</span>
        </button>
      </div>
    </div>
  `;
}

document.addEventListener('keydown', (e) => {
  if (document.querySelector('.modal-backdrop.open')) return;
  if (e.key === 'ArrowDown') { state.focoMenu = state.focoMenu === 3 ? 1 : state.focoMenu + 1; mostrarMenuPrincipal(); }
  if (e.key === 'ArrowUp') { state.focoMenu = state.focoMenu === 1 ? 3 : state.focoMenu - 1; mostrarMenuPrincipal(); }
});

/* Opción 1 */
function abrirRegistro(){['reg-celular','reg-alias','reg-nombre','reg-cumple'].forEach(id=>document.getElementById(id).value='');abrirModal('modal-registro')}
async function guardarRegistro(){
  const payload={celular:document.getElementById('reg-celular').value.trim(),alias:document.getElementById('reg-alias').value.trim(),nombre:document.getElementById('reg-nombre').value.trim(),cumple:document.getElementById('reg-cumple').value.trim()};
  if(!payload.celular||!payload.nombre){showToast('Celular y nombre son obligatorios');return}
  try{
    const d=await api('/api/clientes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    state.clienteActual=d.cliente; cerrarModal('modal-registro'); actualizarBarra();
    showToast(`¡Bienvenido, ${d.cliente.nombre}!`);
    if(document.getElementById('modal-agendar').classList.contains('open')) await poblarClientesAgenda(d.cliente.id);
  }catch(e){showToast(e.message)}
}

/* Opción 2: Informe de Agenda */
function fechasProximosDias(n=5){const a=[],b=new Date();for(let i=0;i<n;i++){const d=new Date(b);d.setDate(b.getDate()+i);a.push(d.toISOString().slice(0,10))}return a}
async function mostrarInformeAgenda(){
  limpiarTimer();
  const dias=fechasProximosDias(5);
  if(!state.fechaInforme||!dias.includes(state.fechaInforme)) state.fechaInforme=dias[0];
  document.getElementById('view-container').innerHTML=`
    <div class="screen-header">
      <button class="btn-hdr" onclick="mostrarMenuPrincipal()">← Menú</button>
      <div class="header-center"><h2 class="header-title">📋 Opción 2 · Agenda</h2><p class="header-sub">Toca un horario libre o una cita</p></div>
      <button class="btn-hdr accent" onclick="abrirRegistro()">+ Cliente</button>
    </div>
    <div class="filter-bar" style="margin-top:12px">
      <div class="filter-row">
        <select id="inf-fecha" onchange="state.fechaInforme=this.value;cargarInformeAgenda()">${dias.map(d=>`<option value="${d}" ${d===state.fechaInforme?'selected':''}>${d}</option>`).join('')}</select>
        <label class="check-inline"><input id="inf-precios" type="checkbox" ${state.verPrecios?'checked':''} onchange="state.verPrecios=this.checked;cargarInformeAgenda()" /><span>Precios</span></label>
        <button class="chip-btn active-toggle" onclick="cargarInformeAgenda()">🔄</button>
      </div>
      <div class="filter-row">
        <button id="btn-orden-inf" class="chip-btn" onclick="state.ordenInforme=state.ordenInforme==='HORA'?'EMPLEADO':'HORA';cargarInformeAgenda()">🔀 ${state.ordenInforme}</button>
        <button id="btn-atend-inf" class="chip-btn warn ${state.soloAtendidas?'active-toggle':''}" onclick="state.soloAtendidas=!state.soloAtendidas;cargarInformeAgenda()">👁 ${state.soloAtendidas?'ATENDIDAS':'TODAS'}</button>
      </div>
    </div>
    <div id="agenda-lista" class="agenda-list"></div>
    <div class="summary-box"><div id="inf-total" class="summary-total"></div><div id="inf-atendidas-resumen" class="summary-sub"></div></div>
  `;
  await cargarInformeAgenda();
}
async function cargarInformeAgenda(){
  try{
    const d=await api(`/api/agenda?fecha=${encodeURIComponent(state.fechaInforme)}`);
    let rows=d.rows||[];
    if(state.soloAtendidas) rows=rows.filter(r=>(r.atendido||'NO').toUpperCase()==='SI');
    const fp=v=>state.verPrecios?`$${Number(v||0).toFixed(2)}`:'******';
    let html='';
    if(state.ordenInforme==='HORA'){
      const ph={}; rows.forEach(r=>{(ph[r.hora]=ph[r.hora]||[]).push(r)});
      for(let h=8;h<=20;h++){
        const hs=`${String(h).padStart(2,'0')}:00`, cs=ph[hs]||[];
        if(cs.length){
          cs.forEach((r,i)=>{const at=(r.atendido||'NO').toUpperCase()==='SI';html+=`<div class="cita-card ${i%2?'alt':''} ${at?'atendida':''}" onclick="abrirModificarCita(${r.id_ser_agen})"><button class="check-box-btn" type="button" onclick="event.stopPropagation();toggleAtendida(${r.id_ser_agen})">${at?'☑':'☐'}</button><div class="cita-body"><div class="cita-top"><span>${i===0?hs:'↳'} · RESERVADO</span><span>${esc(r.nom_servicio)}</span></div><div class="cita-sub">👤 ${esc(r.cliente)} · ✂ ${esc(r.empleado)}</div></div><div class="cita-price">${fp(r.precio)}</div></div>`});
          html+=`<div class="slot-libre agendar-otra" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}','${hs}')"><span>↳ [ AGENDAR OTRA ]</span><span>${fp(0)}</span></div>`;
        }else{
          html+=`<div class="slot-libre ${h%2?'alt':''}" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}','${hs}')"><span><strong>${hs}</strong> · [ DISPONIBLE ]</span><span>${fp(0)}</span></div>`;
        }
      }
    }else{
      if(!rows.length) html='<div class="slot-libre"><span>SIN CITAS</span><span>--</span></div>';
      else{
        const pe={}; rows.forEach(r=>{(pe[r.empleado]=pe[r.empleado]||[]).push(r)});
        Object.keys(pe).sort().forEach(emp=>{
          const cs=pe[emp].sort((a,b)=>a.hora.localeCompare(b.hora));
          const an=cs.filter(c=>(c.atendido||'NO').toUpperCase()==='SI').length;
          html+=`<div class="emp-group-hdr">👤 ${esc(emp)} · ${cs.length} cita(s) · ${an} atendida(s)</div>`;
          cs.forEach((r,i)=>{const at=(r.atendido||'NO').toUpperCase()==='SI';html+=`<div class="cita-card ${i%2?'alt':''} ${at?'atendida':''}" onclick="abrirModificarCita(${r.id_ser_agen})"><button class="check-box-btn" type="button" onclick="event.stopPropagation();toggleAtendida(${r.id_ser_agen})">${at?'☑':'☐'}</button><div class="cita-body"><div class="cita-top"><span>${esc(r.hora)} · RESERVADO</span><span>${esc(r.nom_servicio)}</span></div><div class="cita-sub">👤 ${esc(r.cliente)}</div></div><div class="cita-price">${fp(r.precio)}</div></div>`});
        });
      }
    }
    document.getElementById('agenda-lista').innerHTML=html;
    const ar=rows.filter(r=>(r.atendido||'NO').toUpperCase()==='SI');
    const sa=ar.reduce((a,r)=>a+Number(r.precio||0),0);
    document.getElementById('inf-total').textContent=state.verPrecios?`Sumatoria Total: $${Number(d.total_suma||0).toFixed(2)}`:'Sumatoria Total: [OCULTO]';
    document.getElementById('inf-atendidas-resumen').textContent=state.verPrecios?`Atendidas: ${ar.length} | Ingresos: $${sa.toFixed(2)}`:`Atendidas: ${ar.length} | Ingresos: [OCULTO]`;
  }catch(e){showToast(e.message)}
}
async function toggleAtendida(id){try{await api(`/api/citas/${id}/toggle-atendida`,{method:'POST'});await cargarInformeAgenda()}catch(e){showToast(e.message)}}
async function abrirAgendarSlot(fecha,hora){
  state.agendarFecha=fecha; state.agendarHora=hora; cambiarTabAgenda('AREA');
  document.getElementById('ag-titulo').textContent=`📅 ${fecha} · 🕒 ${hora}`;
  try{
    const d=await api('/api/catalogos-agenda');
    await poblarClientesAgenda(state.clienteActual?.id||null,d.clientes);
    document.getElementById('ag-area').innerHTML='<option value="">-- Área --</option>'+(d.areas||[]).map(a=>`<option value="${a.id_area}">${esc(a.label)}</option>`).join('');
    document.getElementById('ag-serv-area').innerHTML='';
    document.getElementById('ag-emp').innerHTML='<option value="">-- Empleado --</option>'+(d.empleados||[]).map(e=>`<option value="${e.id_empleado}">${esc(e.label)}</option>`).join('');
    document.getElementById('ag-serv-emp').innerHTML='';
    abrirModal('modal-agendar');
  }catch(e){showToast(e.message)}
}
async function poblarClientesAgenda(sid=null,lista=null){
  const l=lista||(await api('/api/catalogos-agenda')).clientes||[];
  const s=document.getElementById('ag-cliente');
  s.innerHTML='<option value="">-- Cliente --</option>';
  l.forEach(c=>{const o=document.createElement('option');o.value=c.id_cliente;o.textContent=c.label;if(sid&&Number(sid)===Number(c.id_cliente))o.selected=true;s.appendChild(o)});
}
function cambiarTabAgenda(m){
  state.agendarModo=m;
  document.getElementById('tab-area').classList.toggle('active',m==='AREA');
  document.getElementById('tab-emp').classList.toggle('active',m==='EMP');
  document.getElementById('panel-por-area').style.display=m==='AREA'?'block':'none';
  document.getElementById('panel-por-emp').style.display=m==='EMP'?'block':'none';
}
async function cargarServiciosPorArea(){const ia=document.getElementById('ag-area').value;const s=document.getElementById('ag-serv-area');s.innerHTML='';if(!ia)return;const d=await api(`/api/servicios?id_area=${encodeURIComponent(ia)}`);s.innerHTML=(d.servicios||[]).map(x=>`<option value="${x.id_servicio}">${esc(x.label)}</option>`).join('')}
async function cargarServiciosPorEmpleado(){const ie=document.getElementById('ag-emp').value;const s=document.getElementById('ag-serv-emp');s.innerHTML='';if(!ie)return;const d=await api(`/api/servicios?id_empleado=${encodeURIComponent(ie)}`);s.innerHTML=(d.servicios||[]).map(x=>`<option value="${x.id_servicio}">${esc(x.label)}</option>`).join('')}
async function confirmarAgendar(){
  const ic=document.getElementById('ag-cliente').value; if(!ic){showToast('Selecciona cliente');return}
  let isv='',ie=null;
  if(state.agendarModo==='AREA'){isv=document.getElementById('ag-serv-area').value;if(!isv){showToast('Selecciona área y servicio');return}}
  else{ie=document.getElementById('ag-emp').value;isv=document.getElementById('ag-serv-emp').value;if(!ie||!isv){showToast('Selecciona empleado y servicio');return}}
  try{
    const d=await api('/api/agenda',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id_cliente:Number(ic),fecha:state.agendarFecha,hora:state.agendarHora,id_servicio:Number(isv),id_empleado:ie?Number(ie):null})});
    cerrarModal('modal-agendar'); showToast(d.message||'Cita agendada'); await cargarInformeAgenda();
  }catch(e){showToast(e.message)}
}
async function abrirModificarCita(id){
  state.modCitaId=id;
  try{
    const d=await api(`/api/citas/${id}`),c=d.cita;
    state.modServiciosCache=d.servicios||[]; state.modEmpActual=c.id_empleado;
    document.getElementById('mod-cliente').textContent=`👤 ${c.cliente}`;
    document.getElementById('mod-celular').textContent=`📱 ${c.celular}`;
    document.getElementById('mod-fecha').value=c.fecha_reserva;
    document.getElementById('mod-hora').value=c.hora;
    document.getElementById('mod-precio').value=Number(c.precio||0).toFixed(2);
    document.getElementById('mod-atendida').checked=(c.atendido||'NO').toUpperCase()==='SI';
    document.getElementById('mod-serv').innerHTML=state.modServiciosCache.map(s=>`<option value="${s.id_servicio}" ${Number(s.id_servicio)===Number(c.id_servicio)?'selected':''}>${esc(s.label)}</option>`).join('');
    await cargarEmpleadosMod(c.id_servicio,c.id_empleado); abrirModal('modal-modificar');
  }catch(e){showToast(e.message)}
}
async function cargarEmpleadosMod(isv,pi=null){const d=await api(`/api/empleados-servicio?id_servicio=${encodeURIComponent(isv)}`);document.getElementById('mod-emp').innerHTML=(d.empleados||[]).map(e=>`<option value="${e.id_empleado}" ${pi&&Number(e.id_empleado)===Number(pi)?'selected':''}>${esc(e.label)}</option>`).join('')}
async function onChangeModServicio(){const isv=Number(document.getElementById('mod-serv').value);const f=state.modServiciosCache.find(s=>Number(s.id_servicio)===isv);if(f)document.getElementById('mod-precio').value=Number(f.precio||0).toFixed(2);await cargarEmpleadosMod(isv,state.modEmpActual)}
async function guardarModificacion(){
  try{
    const d=await api(`/api/citas/${state.modCitaId}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({fecha:document.getElementById('mod-fecha').value.trim(),hora:document.getElementById('mod-hora').value.trim(),id_servicio:Number(document.getElementById('mod-serv').value),id_empleado:Number(document.getElementById('mod-emp').value),precio:Number(document.getElementById('mod-precio').value),atendido:document.getElementById('mod-atendida').checked?'SI':'NO'})});
    cerrarModal('modal-modificar'); showToast(d.message||'Cita modificada'); await cargarInformeAgenda();
  }catch(e){showToast(e.message)}
}
async function eliminarCita(){if(!confirm('¿Borrar esta cita?'))return;try{const d=await api(`/api/citas/${state.modCitaId}`,{method:'DELETE'});cerrarModal('modal-modificar');showToast(d.message||'Eliminada');await cargarInformeAgenda()}catch(e){showToast(e.message)}}

/* Opción 3: Galería / Revista */
async function mostrarGaleria(){
  limpiarTimer(); state.paused=false;
  document.getElementById('view-container').innerHTML=`
    <div class="screen-header">
      <button class="btn-hdr" onclick="mostrarMenuPrincipal()">← Menú</button>
      <div class="header-center"><h2 class="header-title">🖼 Opción 3 · Galería</h2><p class="header-sub">Toca la imagen para pausar</p></div>
      <div style="width:54px"></div>
    </div>
    <div class="filter-bar" style="margin-top:12px">
      <div class="filter-row"><select id="gal-servicio" style="flex:1"></select><button class="chip-btn active-toggle" onclick="buscarGaleria()">🔍 Buscar</button></div>
    </div>
    <div id="gal-stage" class="gallery-stage" onclick="state.paused=!state.paused;renderGaleria()"></div>
    <div id="gal-tag" class="gallery-tag"></div><div id="gal-status" class="gallery-status"></div>
    <div class="gallery-meta"><div id="gal-titulo" class="gallery-title"></div><div id="gal-desc" class="gallery-desc"></div></div>
    <div class="gallery-nav"><button class="nav-arrow" onclick="galNav(-1)">◀</button><div id="gal-counter" class="nav-counter">0/0</div><button class="nav-arrow" onclick="galNav(1)">▶</button></div>
  `;
  try{
    const d=await api('/api/galeria');
    document.getElementById('gal-servicio').innerHTML='<option value="">-- Ver Todos --</option>'+(d.servicios||[]).map(x=>`<option value="${x.id_servicio}">${esc(x.nom_servicio)} [${esc(x.estilo||'Estándar')}]</option>`).join('');
    state.galleryItems=d.items||[]; state.galIdx=0; state.viewIdx=0; renderGaleria();
  }catch(e){showToast(e.message)}
}
async function buscarGaleria(){const id=document.getElementById('gal-servicio').value;const d=await api(`/api/galeria${id?`?id_servicio=${encodeURIComponent(id)}`:''}`);state.paused=false;state.galleryItems=d.items||[];state.galIdx=0;state.viewIdx=0;renderGaleria()}
function galNav(dir){if(!state.galleryItems.length)return;state.galIdx=(state.galIdx+dir+state.galleryItems.length)%state.galleryItems.length;state.viewIdx=0;renderGaleria()}
function renderGaleria(){
  limpiarTimer(); const s=document.getElementById('gal-stage'); if(!s)return;
  if(!state.galleryItems.length){s.innerHTML='<div class="gallery-placeholder">[ Sin registros ]</div>';document.getElementById('gal-counter').textContent='0/0';return}
  const it=state.galleryItems[state.galIdx], vs=[{src:it.frente,label:'1. FRENTE'},{src:it.lado,label:'2. LADO / PERFIL'},{src:it.atras,label:'3. ATRÁS / POSTERIOR'}], v=vs[state.viewIdx%vs.length];
  document.getElementById('gal-titulo').textContent=it.nom_servicio;
  document.getElementById('gal-desc').textContent=`Estilo: ${it.estilo||'—'} | Fecha: ${it.fecha||'—'}\n${it.descripcion||'—'}`;
  document.getElementById('gal-counter').textContent=`${state.galIdx+1}/${state.galleryItems.length}`;
  document.getElementById('gal-tag').textContent=`— ${v.label} —`;
  const st=document.getElementById('gal-status'); st.textContent=state.paused?'⏸ PAUSADO':'▶ REPRODUCIENDO'; st.classList.toggle('paused',state.paused);
  s.innerHTML=v.src?`<img src="${v.src}" alt="${esc(v.label)}" />`:'<div class="gallery-placeholder">[ Sin Toma ]</div>';
  if(!state.paused) state.timerCarrusel=setTimeout(()=>{state.viewIdx=(state.viewIdx+1)%vs.length;renderGaleria()},3000);
}

mostrarMenuPrincipal();
</script>
</body>
</html>
"""


@app.route("/")
def inicio():
    """
    - FUNCION: inicio
    - PROCESO: Entrega el portal index.html (pantalla de operaciones/entrada).
    - RESULTADO: HTML 200 con la ventana principal.
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/menu")
def menu():
    """
    - FUNCION: menu
    - PROCESO: Renderiza la pantalla dedicada del menú (con foco en la Opción 2)
      y las vistas de las opciones 1, 2 y 3.
    - RESULTADO: HTML 200 del menú interactivo.
    """
    return render_template_string(MENU_HTML)


@app.route("/api/salud")
@handle_db_errors
def salud():
    """
    - FUNCION: salud
    - PROCESO: Comprueba conexión rápida a Neon PostgreSQL.
    - RESULTADO: JSON con ok=True si la base responde.
    """
    conn = conectar_bd()
    conn.close()
    return jsonify({"ok": True, "motor_bd": "Neon PostgreSQL"})


@app.route("/api/clientes", methods=["POST"])
@handle_db_errors
def crear_cliente():
    """
    - FUNCION: crear_cliente (Opción 1)
    - PROCESO: Valida celular/nombre e inserta un nuevo cliente en Neon.
    - RESULTADO: JSON con el cliente creado y su id_cliente.
    """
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
        cur.execute("INSERT INTO cliente (nro_celular, nombre_apellido, dia_cumpleanos) VALUES (%s, %s, %s) RETURNING id_cliente", (celular, nombre_final, cumple))
        id_cli = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "cliente": {"id": id_cli, "celular": celular, "nombre": nombre_final}})


@app.route("/api/agenda", methods=["GET"])
@handle_db_errors
def obtener_agenda():
    """
    - FUNCION: obtener_agenda (Opción 2)
    - PROCESO: Consulta las citas de una fecha y calcula la sumatoria del día.
    - RESULTADO: JSON con rows y total_suma.
    """
    fecha = (request.args.get("fecha") or "").strip() or datetime.date.today().strftime("%Y-%m-%d")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT sa.id_ser_agen, sa.hora, s.nom_servicio, e.nombres || ' ' || e.apellidos,
                   c.nombre_apellido, sa.precio, e.id_empleado, sa.atendido
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            JOIN servicio s ON sa.id_servicio = s.id_servicio
            JOIN empleado e ON sa.id_empleado = e.id_empleado
            JOIN cliente c ON a.id_cliente = c.id_cliente
            WHERE a.fecha_reserva = %s
            ORDER BY sa.hora ASC, e.nombres ASC, e.apellidos ASC
            """,
            (fecha,),
        )
        rows = [{"id_ser_agen": r[0], "hora": r[1], "nom_servicio": r[2], "empleado": r[3], "cliente": r[4], "precio": float(r[5] or 0.0), "id_empleado": r[6], "atendido": (r[7] or "NO").upper()} for r in cur.fetchall()]
        cur.execute("SELECT SUM(sa.precio) FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE a.fecha_reserva = %s", (fecha,))
        total_suma = float(cur.fetchone()[0] or 0.0)
    finally:
        conn.close()
    return jsonify({"ok": True, "fecha": fecha, "rows": rows, "total_suma": total_suma})


@app.route("/api/catalogos-agenda", methods=["GET"])
@handle_db_errors
def catalogos_agenda():
    """
    - FUNCION: catalogos_agenda (Opción 2)
    - PROCESO: Carga clientes, áreas operativas/de servicio y empleados.
    - RESULTADO: JSON con las listas para agendar por Área o por Empleado.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC")
        clientes = [{"id_cliente": r[0], "label": f"{r[1]} - {r[2]}"} for r in cur.fetchall()]
        cur.execute("SELECT id_area, nom_area, nom_departamento FROM area WHERE UPPER(COALESCE(nom_area, '')) LIKE '%%OPERATIV%%' OR UPPER(COALESCE(nom_departamento, '')) LIKE '%%SERVICI%%' ORDER BY nom_area ASC, nom_departamento ASC")
        areas = [{"id_area": r[0], "label": f"{r[1]} - {r[2] or 'General'}"} for r in cur.fetchall()]
        cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC")
        empleados = [{"id_empleado": r[0], "label": f"{r[1]} {r[2]}"} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "clientes": clientes, "areas": areas, "empleados": empleados})


@app.route("/api/servicios", methods=["GET"])
@handle_db_errors
def listar_servicios():
    """
    - FUNCION: listar_servicios (Opción 2)
    - PROCESO: Filtra servicios por id_area o por id_empleado activo.
    - RESULTADO: JSON con la lista de servicios disponibles.
    """
    id_area = request.args.get("id_area")
    id_emp = request.args.get("id_empleado")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        if id_area:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC", (int(id_area),))
        elif id_emp:
            cur.execute("SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio FROM servicio s JOIN empleado_servicio es ON s.id_servicio = es.id_servicio WHERE es.id_empleado = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI' ORDER BY s.nom_servicio ASC", (int(id_emp),))
        else:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": r[0], "precio": float(r[3] or 0.0), "label": f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}"} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios})


@app.route("/api/empleados-servicio", methods=["GET"])
@handle_db_errors
def empleados_por_servicio():
    """
    - FUNCION: empleados_por_servicio (Opción 2)
    - PROCESO: Busca empleados activos habilitados para un servicio.
    - RESULTADO: JSON con la lista de empleados.
    """
    id_serv = request.args.get("id_servicio")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT e.id_empleado, e.nombres || ' ' || e.apellidos FROM empleado e JOIN empleado_servicio es ON e.id_empleado = es.id_empleado WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI' ORDER BY e.nombres ASC", (int(id_serv),))
        empleados = [{"id_empleado": r[0], "label": r[1]} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "empleados": empleados})


@app.route("/api/agenda", methods=["POST"])
@handle_db_errors
def crear_cita_agenda():
    """
    - FUNCION: crear_cita_agenda (Opción 2)
    - PROCESO: Valida máximo 3 servicios/día, choques del cliente y disponibilidad
      del empleado (asignando uno libre si se agendó por Área), luego guarda en Neon.
    - RESULTADO: JSON confirmando la cita o indicando el motivo del rechazo.
    """
    payload = request.get_json(force=True) or {}
    id_cli, fecha, hora, id_serv, id_emp = payload.get("id_cliente"), (payload.get("fecha") or "").strip(), (payload.get("hora") or "").strip(), payload.get("id_servicio"), payload.get("id_empleado")
    if not id_cli or not fecha or not hora or not id_serv:
        return jsonify({"ok": False, "error": "Faltan datos"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE a.id_cliente = %s AND a.fecha_reserva = %s", (int(id_cli), fecha))
        if cur.fetchone()[0] >= 3:
            return jsonify({"ok": False, "error": "Máximo 3 servicios/día"}), 400
        cur.execute("SELECT COUNT(*) FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s", (int(id_cli), fecha, hora))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente ya tiene cita a esa hora"}), 400
        cur.execute("SELECT precio FROM servicio WHERE id_servicio = %s", (int(id_serv),))
        r = cur.fetchone()
        if not r:
            return jsonify({"ok": False, "error": "Servicio no encontrado"}), 404
        precio = float(r[0] or 0.0)
        emp_asignado = int(id_emp) if id_emp else None
        if emp_asignado is None:
            cur.execute("SELECT e.id_empleado FROM empleado e JOIN empleado_servicio es ON e.id_empleado = es.id_empleado WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'", (int(id_serv),))
            for cand in [row[0] for row in cur.fetchall()]:
                if not _empleado_ocupado(cur, cand, fecha, hora):
                    emp_asignado = cand
                    break
            if emp_asignado is None:
                return jsonify({"ok": False, "error": "No hay empleado disponible"}), 409
        elif _empleado_ocupado(cur, emp_asignado, fecha, hora):
            return jsonify({"ok": False, "error": "Empleado ocupado"}), 409
        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("SELECT id_agenda FROM agenda WHERE id_cliente = %s AND fecha_reserva = %s ORDER BY id_agenda DESC LIMIT 1", (int(id_cli), fecha))
        ra = cur.fetchone()
        if ra:
            id_ag = ra[0]
            cur.execute("INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s, %s, %s, %s, %s, 'NO')", (id_ag, int(id_serv), emp_asignado, hora, precio))
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_ag,))
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (float(cur.fetchone()[0] or 0.0), id_ag))
        else:
            cur.execute("INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina) VALUES (%s, %s, %s, %s, 0) RETURNING id_agenda", (int(id_cli), fs, fecha, precio))
            id_ag = cur.fetchone()[0]
            cur.execute("INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s, %s, %s, %s, %s, 'NO')", (id_ag, int(id_serv), emp_asignado, hora, precio))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": f"Cita agendada para las {hora}"})


@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
@handle_db_errors
def toggle_atendida(id_ser_agen):
    """
    - FUNCION: toggle_atendida (Opción 2)
    - PROCESO: Alterna el estado atendido entre SI y NO.
    - RESULTADO: JSON con el nuevo estado.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT atendido FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
        cur.execute("UPDATE servicios_agendados SET atendido = %s WHERE id_ser_agen = %s", (nuevo, id_ser_agen))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "atendido": nuevo})


@app.route("/api/citas/<int:id_ser_agen>", methods=["GET"])
@handle_db_errors
def obtener_cita(id_ser_agen):
    """
    - FUNCION: obtener_cita (Opción 2)
    - PROCESO: Lee los datos de una cita y el catálogo de servicios para editarla.
    - RESULTADO: JSON con cita y servicios.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT sa.id_agenda, sa.id_servicio, sa.id_empleado, sa.hora, sa.precio, a.fecha_reserva, c.nombre_apellido, c.nro_celular, sa.atendido FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda JOIN cliente c ON a.id_cliente = c.id_cliente WHERE sa.id_ser_agen = %s", (id_ser_agen,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": s[0], "precio": float(s[3] or 0.0), "label": f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}"} for s in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "cita": {"id_ser_agen": id_ser_agen, "id_agenda": row[0], "id_servicio": row[1], "id_empleado": row[2], "hora": row[3], "precio": float(row[4] or 0.0), "fecha_reserva": str(row[5]), "cliente": row[6], "celular": row[7], "atendido": (row[8] or "NO").upper()}, "servicios": servicios})


@app.route("/api/citas/<int:id_ser_agen>", methods=["PUT"])
@handle_db_errors
def actualizar_cita(id_ser_agen):
    """
    - FUNCION: actualizar_cita (Opción 2)
    - PROCESO: Valida choques y duplicados, actualiza la cita y recalcula el total.
    - RESULTADO: JSON confirmando la modificación.
    """
    p = request.get_json(force=True) or {}
    nf, nh, ns, ne, np_ = (p.get("fecha") or "").strip(), (p.get("hora") or "").strip(), p.get("id_servicio"), p.get("id_empleado"), float(p.get("precio", 0.0))
    na = "SI" if (p.get("atendido") or "NO").upper() == "SI" else "NO"
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT sa.id_agenda, a.id_cliente, a.propina FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s", (id_ser_agen,))
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        id_agenda, id_cli, propina = base
        if _empleado_ocupado(cur, int(ne), nf, nh, excluir=id_ser_agen):
            return jsonify({"ok": False, "error": "Empleado ocupado"}), 409
        cur.execute("UPDATE servicios_agendados SET id_servicio = %s, id_empleado = %s, hora = %s, precio = %s, atendido = %s WHERE id_ser_agen = %s", (int(ns), int(ne), nh, np_, na, id_ser_agen))
        cur.execute("UPDATE agenda SET fecha_reserva = %s WHERE id_agenda = %s", (nf, id_agenda))
        cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (float(cur.fetchone()[0] or 0.0) + float(propina or 0.0), id_agenda))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Cita modificada"})


@app.route("/api/citas/<int:id_ser_agen>", methods=["DELETE"])
@handle_db_errors
def borrar_cita(id_ser_agen):
    """
    - FUNCION: borrar_cita (Opción 2)
    - PROCESO: Elimina el servicio agendado y limpia o recalcula la agenda padre.
    - RESULTADO: JSON confirmando la eliminación.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT sa.id_agenda, a.propina FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s", (id_ser_agen,))
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        id_agenda, propina = base
        cur.execute("DELETE FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        if cur.fetchone()[0] == 0:
            cur.execute("DELETE FROM agenda WHERE id_agenda = %s", (id_agenda,))
        else:
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (float(cur.fetchone()[0] or 0.0) + float(propina or 0.0), id_agenda))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Cita eliminada"})


@app.route("/api/galeria", methods=["GET"])
@handle_db_errors
def obtener_galeria():
    """
    - FUNCION: obtener_galeria (Opción 3)
    - PROCESO: Consulta servicios y fotos activas (frente, lado, atrás) en Neon.
    - RESULTADO: JSON con servicios e items normalizados para el carrusel.
    """
    id_serv = (request.args.get("id_servicio") or "").strip()
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2]} for r in cur.fetchall()]
        if id_serv:
            cur.execute("SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI' ORDER BY g.id_galeria DESC", (int(id_serv),))
        else:
            cur.execute("SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio WHERE UPPER(COALESCE(g.activo, 'SI')) = 'SI' ORDER BY s.nom_servicio, g.id_galeria DESC")
        items = [{"nom_servicio": r[0], "estilo": r[1], "frente": normalizar_imagen_src(r[2]), "lado": normalizar_imagen_src(r[3]), "atras": normalizar_imagen_src(r[4]), "descripcion": r[5], "fecha": str(r[6] or "")} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios, "items": items})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False, use_reloader=False, threaded=True)
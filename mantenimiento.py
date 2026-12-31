"""
BAR SAP — Módulo de Mantenimiento (mantenimiento.py)
Permite administrar empleados, áreas/cargos, servicios, asignaciones,
galería de fotos (subir y eliminar), informes por rango de fechas
y gestión de usuarios administradores (visible solo para el superadmin 'admin').

Todo el acceso está protegido con autenticación contra la tabla usuarios_admin en Neon.
"""
import datetime
import os
from functools import wraps
from flask import Blueprint, Flask, jsonify, render_template_string, request, session
from werkzeug.security import check_password_hash, generate_password_hash
import psycopg2

# Creamos un Blueprint para que pueda montarse dentro de nuevo.py
# y también ejecutarse solo si alguien corre `gunicorn mantenimiento:app`
mant_bp = Blueprint("mantenimiento", __name__)

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - ¿PARA QUÉ ES?: Prepara la dirección de conexión a la base de datos Neon.
    - ¿QUÉ HACE?: Quita parámetros que a veces dan error (channel_binding) y se
      asegura de que incluya sslmode=require para que la conexión viaje cifrada.
    - ¿QUÉ RETORNA?: Un texto (str) con la URL limpia y lista para conectarse.
    """
    limpia = (url or "").strip()
    for p in ("&channel_binding=require", "?channel_binding=require", "channel_binding=require"):
        limpia = limpia.replace(p, "")
    if limpia and "sslmode=require" not in limpia:
        limpia += ("&" if "?" in limpia else "?") + "sslmode=require"
    return limpia


def conectar_bd():
    """
    - ¿PARA QUÉ ES?: Abrir una conexión con la base de datos en la nube (Neon PostgreSQL).
    - ¿QUÉ HACE?: Lee la variable DATABASE_URL, la limpia usando normalizar_url_neon
      y se conecta con un tiempo máximo de espera de 10 segundos.
    - ¿QUÉ RETORNA?: Un objeto de conexión activo para poder hacer consultas SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


def inicializar_tabla_admin():
    """
    - ¿PARA QUÉ ES?: Garantizar que exista la tabla de usuarios y al menos un administrador.
    - ¿QUÉ HACE?: Crea la tabla `usuarios_admin` si aún no existe. Si está vacía,
      inserta el usuario inicial (por defecto 'admin' con clave 'admin123',
      o lo que indiquen las variables de entorno ADMIN_USER y ADMIN_PASS),
      guardando la contraseña de forma segura (encriptada/hasheada).
    - ¿QUÉ RETORNA?: No retorna valor (None); deja la base de datos lista para usar.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS usuarios_admin (
                id_usuario SERIAL PRIMARY KEY,
                usuario VARCHAR(60) UNIQUE NOT NULL,
                clave_hash TEXT NOT NULL,
                rol VARCHAR(30) DEFAULT 'ADMIN',
                activo VARCHAR(2) DEFAULT 'SI'
            )
        """)
        cur.execute("SELECT COUNT(*) FROM usuarios_admin")
        if cur.fetchone()[0] == 0:
            usr = os.environ.get("ADMIN_USER", "admin").strip()
            pwd = os.environ.get("ADMIN_PASS", "admin123").strip()
            cur.execute(
                "INSERT INTO usuarios_admin (usuario, clave_hash, rol, activo) VALUES (%s, %s, 'ADMIN', 'SI')",
                (usr, generate_password_hash(pwd)),
            )
        conn.commit()
    finally:
        conn.close()


def handle_db_errors(fn):
    """
    - ¿PARA QUÉ ES?: Proteger las rutas de la API para que el servidor no se caiga si hay un error.
    - ¿QUÉ HACE?: Envuelve una función y atrapa cualquier fallo (como datos duplicados
      o problemas de red) para responder siempre con un mensaje JSON claro.
    - ¿QUÉ RETORNA?: La respuesta normal si todo sale bien, o un JSON con `ok: False` y el error.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            nombre = type(exc).__name__
            if "Integrity" in nombre or "Unique" in nombre:
                return jsonify({"ok": False, "error": f"Conflicto de datos/duplicado: {exc}"}), 409
            return jsonify({"ok": False, "error": str(exc)}), 500
    return wrapper


def requerir_admin(fn):
    """
    - ¿PARA QUÉ ES?: Evitar que personas sin permiso usen las funciones de mantenimiento.
    - ¿QUÉ HACE?: Revisa si en la sesión actual existe la marca `admin_ok = True`.
    - ¿QUÉ RETORNA?: Ejecuta la ruta solicitada si inició sesión, o devuelve error 401.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_ok"):
            return jsonify({"ok": False, "error": "Acceso denegado. Inicia sesión primero."}), 401
        return fn(*args, **kwargs)
    return wrapper


def requerir_superadmin(fn):
    """
    - ¿PARA QUÉ ES?: Proteger la gestión de usuarios (agregar, modificar y eliminar).
    - ¿QUÉ HACE?: Comprueba que la sesión esté activa Y que el usuario logueado sea
      exactamente el superadministrador ('admin' autenticado con su clave).
    - ¿QUÉ RETORNA?: Ejecuta la ruta si es superadmin, o devuelve error 403 (prohibido).
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_ok") or not session.get("is_superadmin"):
            return jsonify({"ok": False, "error": "Solo el usuario principal (admin) puede gestionar usuarios."}), 403
        return fn(*args, **kwargs)
    return wrapper


MANT_HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>BAR SAP — Mantenimiento</title>
<style>
:root{
  --bg:#070605;--surface:#0E0B09;--card:#16120E;--input:#241D16;
  --fg:#F8FAFC;--muted:#C7B9A5;--accent:#F59E0B;--bright:#FDE68A;
  --ok:#22C55E;--danger:#DC2626;--border:rgba(245,158,11,0.35);
}
*{box-sizing:border-box}
body{margin:0;padding:16px;background:radial-gradient(circle at top,#1b130b 0%,var(--bg) 65%);color:var(--fg);font-family:system-ui,-apple-system,sans-serif;min-height:100vh}
.wrap{max-width:820px;margin:0 auto;background:rgba(14,11,9,0.96);border:1px solid var(--border);border-radius:18px;padding:18px;box-shadow:0 16px 40px rgba(0,0,0,0.55)}
.hdr{display:flex;justify-content:space-between;align-items:center;gap:10px;border-bottom:1px solid var(--border);padding-bottom:12px;margin-bottom:16px;flex-wrap:wrap}
h1{margin:0;font-size:20px;color:var(--bright)}
.sub{font-size:12px;color:var(--muted)}
.btn{background:var(--accent);color:#070605;border:1px solid var(--accent);border-radius:10px;padding:9px 14px;font-weight:800;cursor:pointer;text-decoration:none;font-size:13px}
.btn-dark{background:var(--input);color:var(--bright);border:1px solid var(--border)}
.btn-danger{background:var(--danger);color:#fff;border:1px solid var(--danger)}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
.tab{background:var(--card);color:var(--muted);border:1px solid var(--border);border-radius:10px;padding:8px 12px;font-size:12px;font-weight:800;cursor:pointer}
.tab.active{background:var(--accent);color:#070605}
.panel{display:none}
.panel.active{display:block}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px;margin-bottom:12px}
label{display:block;font-size:12px;color:var(--muted);margin:8px 0 4px;font-weight:700}
input,select,textarea{width:100%;padding:9px 10px;border-radius:10px;border:1px solid var(--border);background:var(--input);color:var(--fg);font-size:13px}
.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
@media(max-width:600px){.row{grid-template-columns:1fr}}
table{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}
th,td{padding:8px;border-bottom:1px solid rgba(245,158,11,0.18);text-align:left;vertical-align:middle}
th{color:var(--bright);background:#201811}
.msg{margin-top:10px;font-size:13px;color:var(--bright);min-height:18px}
.login-box{max-width:360px;margin:30px auto}
.badge-si{color:var(--ok);font-weight:800}
.badge-no{color:#f87171;font-weight:800}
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

<div class="wrap">
  <div class="hdr">
    <div>
      <h1>🛠 BAR SAP — Mantenimiento</h1>
      <div class="sub">Controlado por autenticación en Neon PostgreSQL</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center">
      <a class="btn btn-dark" href="/">← Portal</a>
      <button id="btn-logout" class="btn btn-danger" style="display:none" onclick="cerrarSesion()">Salir</button>
    </div>
  </div>

  <!-- Pantalla de Login -->
  <div id="vista-login" class="card login-box">
    <h2 style="margin-top:0;color:var(--bright);text-align:center">🔐 Acceso Administrativo</h2>
    <label>Usuario</label>
    <input id="login-usuario" placeholder="admin" />
    <label>Contraseña</label>
    <input id="login-clave" type="password" placeholder="••••••" />
    <button class="btn" style="width:100%;margin-top:14px" onclick="iniciarSesion()">Ingresar</button>
    <div id="login-msg" class="msg"></div>
  </div>

  <!-- Panel principal (visible solo tras login) -->
  <div id="vista-admin" style="display:none">
    <div class="tabs">
      <button class="tab active" onclick="abrirTab('empleados',this)">1. Empleados</button>
      <button class="tab" onclick="abrirTab('areas',this)">2. Áreas y Servicios</button>
      <button class="tab" onclick="abrirTab('asignaciones',this)">3. Asignaciones</button>
      <button class="tab" onclick="abrirTab('fotos',this)">4. Fotos / Galería</button>
      <button class="tab" onclick="abrirTab('informes',this)">5. Informes</button>
      <!-- Pestaña 6: Solo visible si el usuario se logueó como admin / admin123 -->
      <button id="tab-btn-usuarios" class="tab" style="display:none" onclick="abrirTab('usuarios',this)">6. Usuarios</button>
    </div>

    <!-- TAB 1: EMPLEADOS -->
    <div id="tab-empleados" class="panel active">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Registrar / Modificar Empleado</h3>
        <input type="hidden" id="emp-id" />
        <div class="row">
          <div><label>Nombres *</label><input id="emp-nombres" placeholder="Carlos" /></div>
          <div><label>Apellidos *</label><input id="emp-apellidos" placeholder="Pérez" /></div>
        </div>
        <div style="display:flex;gap:8px;margin-top:12px">
          <button class="btn" onclick="guardarEmpleado()">💾 Guardar</button>
          <button class="btn btn-dark" onclick="limpiarFormEmpleado()">Nuevo / Limpiar</button>
        </div>
        <div id="emp-msg" class="msg"></div>
      </div>
      <div class="card">
        <strong>Lista de Empleados</strong>
        <table><thead><tr><th>ID</th><th>Nombre Completo</th><th>Acciones</th></tr></thead><tbody id="tbody-emp"></tbody></table>
      </div>
    </div>

    <!-- TAB 2: ÁREAS Y SERVICIOS -->
    <div id="tab-areas" class="panel">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Registrar Área / Departamento</h3>
        <div class="row">
          <div><label>Nombre del Área *</label><input id="area-nom" placeholder="OPERATIVA" /></div>
          <div><label>Departamento / Cargo</label><input id="area-dep" placeholder="SERVICIOS BARBERÍA" /></div>
        </div>
        <button class="btn" style="margin-top:10px" onclick="guardarArea()">➕ Crear Área</button>
        <div id="area-msg" class="msg"></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Registrar Servicio</h3>
        <div class="row">
          <div><label>Área *</label><select id="srv-area"></select></div>
          <div><label>Nombre Servicio *</label><input id="srv-nom" placeholder="Corte Clásico" /></div>
          <div><label>Estilo</label><input id="srv-estilo" placeholder="Fade / Degradado" /></div>
          <div><label>Precio ($) *</label><input id="srv-precio" type="number" step="0.01" placeholder="10.00" /></div>
        </div>
        <button class="btn" style="margin-top:10px" onclick="guardarServicio()">➕ Crear Servicio</button>
        <div id="srv-msg" class="msg"></div>
        <table><thead><tr><th>ID</th><th>Área</th><th>Servicio</th><th>Precio</th><th></th></tr></thead><tbody id="tbody-srv"></tbody></table>
      </div>
    </div>

    <!-- TAB 3: ASIGNACIONES -->
    <div id="tab-asignaciones" class="panel">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Asignar Servicio a Empleado</h3>
        <div class="row">
          <div><label>Empleado *</label><select id="asig-emp"></select></div>
          <div><label>Servicio *</label><select id="asig-srv"></select></div>
        </div>
        <button class="btn" style="margin-top:10px" onclick="guardarAsignacion()">🔗 Asignar / Activar</button>
        <div id="asig-msg" class="msg"></div>
        <table><thead><tr><th>Empleado</th><th>Servicio</th><th>Activo</th><th>Acción</th></tr></thead><tbody id="tbody-asig"></tbody></table>
      </div>
    </div>

    <!-- TAB 4: FOTOS / GALERÍA -->
    <div id="tab-fotos" class="panel">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Cargar Fotos a la Galería</h3>
        <label>Servicio *</label><select id="foto-srv"></select>
        <label>Descripción</label><input id="foto-desc" placeholder="Corte degradado alto con barba" />
        <div class="row">
          <div><label>Foto 1: Frente *</label><input id="foto-frente" type="file" accept="image/*" /></div>
          <div><label>Foto 2: Lado / Perfil</label><input id="foto-lado" type="file" accept="image/*" /></div>
        </div>
        <label>Foto 3: Atrás / Posterior</label><input id="foto-atras" type="file" accept="image/*" />
        <button class="btn" style="margin-top:12px" onclick="subirFotoGaleria()">📸 Subir a Neon</button>
        <div id="foto-msg" class="msg"></div>
      </div>
      <div class="card">
        <strong>Fotos cargadas en la Galería</strong>
        <table>
          <thead><tr><th>ID</th><th>Servicio</th><th>Descripción</th><th>Fecha</th><th>Acción</th></tr></thead>
          <tbody id="tbody-gal"></tbody>
        </table>
      </div>
    </div>

    <!-- TAB 5: INFORMES -->
    <div id="tab-informes" class="panel">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">Informes por Rango de Fecha</h3>
        <div class="row">
          <div><label>Desde</label><input id="inf-desde" type="date" /></div>
          <div><label>Hasta</label><input id="inf-hasta" type="date" /></div>
        </div>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
          <button class="btn" onclick="cargarInforme('HORAS')">📊 Informe 1: Por Horas</button>
          <button class="btn btn-dark" onclick="cargarInforme('EMPLEADO')">👤 Informe 2: Por Empleado</button>
        </div>
        <div id="inf-resumen" class="msg"></div>
        <div id="inf-contenedor"></div>
      </div>
    </div>

    <!-- TAB 6: USUARIOS (Solo visible para admin / admin123) -->
    <div id="tab-usuarios" class="panel">
      <div class="card">
        <h3 style="margin-top:0;color:var(--bright)">👥 Agregar / Modificar Usuario Administrador</h3>
        <input type="hidden" id="usr-id" />
        <div class="row">
          <div><label>Usuario *</label><input id="usr-nombre" placeholder="operador1" /></div>
          <div><label>Contraseña (vacía si no cambia al editar)</label><input id="usr-clave" type="password" placeholder="••••••" /></div>
          <div>
            <label>Rol</label>
            <select id="usr-rol">
              <option value="ADMIN">ADMIN</option>
              <option value="OPERADOR">OPERADOR</option>
            </select>
          </div>
          <div>
            <label>Activo</label>
            <select id="usr-activo">
              <option value="SI">SI</option>
              <option value="NO">NO</option>
            </select>
          </div>
        </div>
        <div style="display:flex;gap:8px;margin-top:12px">
          <button class="btn" onclick="guardarUsuario()">💾 Guardar Usuario</button>
          <button class="btn btn-dark" onclick="limpiarFormUsuario()">Nuevo / Limpiar</button>
        </div>
        <div id="usr-msg" class="msg"></div>
      </div>
      <div class="card">
        <strong>Lista de Usuarios en Neon</strong>
        <table>
          <thead><tr><th>ID</th><th>Usuario</th><th>Rol</th><th>Activo</th><th>Acciones</th></tr></thead>
          <tbody id="tbody-usr"></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<script>
const $ = (id) => document.getElementById(id);

let _busyCount = 0;
let _esSuperAdmin = false;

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

const esc = (s) => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

function abrirTab(nombre, btn) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  $('tab-' + nombre).classList.add('active');
  btn.classList.add('active');
}

async function iniciarSesion() {
  $('login-msg').textContent = 'Verificando...';
  try {
    const d = await apiConAviso('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ usuario: $('login-usuario').value.trim(), clave: $('login-clave').value })
    }, 'Verificando credenciales...', 'Autenticando en Neon');
    _esSuperAdmin = Boolean(d.is_superadmin);
    $('vista-login').style.display = 'none';
    $('vista-admin').style.display = 'block';
    $('btn-logout').style.display = 'inline-block';
    $('tab-btn-usuarios').style.display = _esSuperAdmin ? 'inline-block' : 'none';
    const hoy = new Date().toISOString().slice(0, 10);
    $('inf-desde').value = hoy;
    $('inf-hasta').value = hoy;
    await cargarTodo();
  } catch (e) {
    $('login-msg').textContent = e.message;
  }
}

async function cerrarSesion() {
  await apiConAviso('/api/admin/logout', { method: 'POST' }, 'Cerrando sesión...', 'Limpiando acceso admin');
  location.reload();
}

async function cargarTodo() {
  const d = await apiConAviso('/api/admin/resumen', {}, 'Cargando datos...', 'Leyendo empleados, áreas, servicios y galería');

  $('tbody-emp').innerHTML = d.empleados.map(e => `
    <tr>
      <td>${e.id_empleado}</td>
      <td>${esc(e.nombres)} ${esc(e.apellidos)}</td>
      <td style="white-space:nowrap">
        <button class="tab" onclick="editarEmpleado(${e.id_empleado},'${esc(e.nombres)}','${esc(e.apellidos)}')">Editar</button>
        <button class="tab" style="background:#7f1d1d;color:#fff" onclick="eliminarEmpleado(${e.id_empleado})">Eliminar</button>
      </td>
    </tr>`).join('');

  const optAreas = d.areas.map(a => `<option value="${a.id_area}">${esc(a.nom_area)} - ${esc(a.nom_departamento || 'General')}</option>`).join('');
  $('srv-area').innerHTML = optAreas;
  const optEmp = d.empleados.map(e => `<option value="${e.id_empleado}">${esc(e.nombres)} ${esc(e.apellidos)}</option>`).join('');
  $('asig-emp').innerHTML = optEmp;
  const optSrv = d.servicios.map(s => `<option value="${s.id_servicio}">${esc(s.nom_servicio)} [${esc(s.estilo || 'Estándar')}]</option>`).join('');
  $('asig-srv').innerHTML = optSrv;
  $('foto-srv').innerHTML = optSrv;

  $('tbody-srv').innerHTML = d.servicios.map(s => `
    <tr>
      <td>${s.id_servicio}</td><td>${esc(s.nom_area)}</td>
      <td>${esc(s.nom_servicio)}</td><td>$${Number(s.precio).toFixed(2)}</td>
      <td><button class="tab" style="background:#7f1d1d;color:#fff" onclick="eliminarServicio(${s.id_servicio})">Borrar</button></td>
    </tr>`).join('');

  $('tbody-asig').innerHTML = d.asignaciones.map(a => `
    <tr>
      <td>${esc(a.empleado)}</td><td>${esc(a.servicio)}</td>
      <td class="${a.activo==='SI'?'badge-si':'badge-no'}">${a.activo}</td>
      <td><button class="tab" onclick="toggleAsignacion(${a.id_empleado},${a.id_servicio})">Cambiar</button></td>
    </tr>`).join('');

  $('tbody-gal').innerHTML = (d.galeria || []).map(g => `
    <tr>
      <td>${g.id_galeria}</td>
      <td>${esc(g.servicio)}</td>
      <td>${esc(g.descripcion || '—')}</td>
      <td>${esc(g.fecha || '—')}</td>
      <td><button class="tab" style="background:#7f1d1d;color:#fff" onclick="eliminarFotoGaleria(${g.id_galeria})">Borrar</button></td>
    </tr>`).join('');

  if (_esSuperAdmin) {
    await cargarUsuarios();
  }
}

/* --- Empleados --- */
function editarEmpleado(id, n, a) {
  $('emp-id').value = id; $('emp-nombres').value = n; $('emp-apellidos').value = a;
}
function limpiarFormEmpleado() {
  $('emp-id').value = ''; $('emp-nombres').value = ''; $('emp-apellidos').value = ''; $('emp-msg').textContent = '';
}
async function guardarEmpleado() {
  const id = $('emp-id').value;
  const body = JSON.stringify({ nombres: $('emp-nombres').value.trim(), apellidos: $('emp-apellidos').value.trim() });
  try {
    const d = id
      ? await apiConAviso(`/api/admin/empleados/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body }, 'Actualizando empleado...', 'Guardando cambios en Neon')
      : await apiConAviso('/api/admin/empleados', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }, 'Guardando empleado...', 'Registrando en Neon');
    $('emp-msg').textContent = d.message;
    limpiarFormEmpleado(); await cargarTodo();
  } catch (e) { $('emp-msg').textContent = e.message; }
}
async function eliminarEmpleado(id) {
  if (!confirm('¿Eliminar empleado? Si tiene citas agendadas se bloqueará para proteger el historial.')) return;
  try {
    const d = await apiConAviso(`/api/admin/empleados/${id}`, { method: 'DELETE' }, 'Eliminando empleado...', 'Verificando relaciones en Neon');
    $('emp-msg').textContent = d.message; await cargarTodo();
  } catch (e) { $('emp-msg').textContent = e.message; }
}

/* --- Áreas y Servicios --- */
async function guardarArea() {
  try {
    const d = await apiConAviso('/api/admin/areas', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nom_area: $('area-nom').value.trim(), nom_departamento: $('area-dep').value.trim() })
    }, 'Creando área...', 'Guardando en Neon');
    $('area-msg').textContent = d.message; $('area-nom').value = ''; $('area-dep').value = ''; await cargarTodo();
  } catch (e) { $('area-msg').textContent = e.message; }
}
async function guardarServicio() {
  try {
    const d = await apiConAviso('/api/admin/servicios', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id_area: Number($('srv-area').value), nom_servicio: $('srv-nom').value.trim(),
        estilo: $('srv-estilo').value.trim(), precio: Number($('srv-precio').value)
      })
    }, 'Guardando servicio...', 'Registrando en Neon');
    $('srv-msg').textContent = d.message; $('srv-nom').value = ''; $('srv-estilo').value = ''; $('srv-precio').value = ''; await cargarTodo();
  } catch (e) { $('srv-msg').textContent = e.message; }
}
async function eliminarServicio(id) {
  if (!confirm('¿Eliminar servicio?')) return;
  try {
    const d = await apiConAviso(`/api/admin/servicios/${id}`, { method: 'DELETE' }, 'Eliminando servicio...', 'Verificando citas y fotos');
    $('srv-msg').textContent = d.message; await cargarTodo();
  } catch (e) { $('srv-msg').textContent = e.message; }
}

/* --- Asignaciones --- */
async function guardarAsignacion() {
  try {
    const d = await apiConAviso('/api/admin/asignaciones', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id_empleado: Number($('asig-emp').value), id_servicio: Number($('asig-srv').value) })
    }, 'Asignando servicio...', 'Actualizando empleado_servicio');
    $('asig-msg').textContent = d.message; await cargarTodo();
  } catch (e) { $('asig-msg').textContent = e.message; }
}
async function toggleAsignacion(ie, isv) {
  try {
    await apiConAviso('/api/admin/asignaciones/toggle', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id_empleado: ie, id_servicio: isv })
    }, 'Actualizando estado...', 'Cambiando disponibilidad');
    await cargarTodo();
  } catch (e) { $('asig-msg').textContent = e.message; }
}

/* --- Fotos / Galería --- */
function leerArchivoBase64(input) {
  return new Promise((resolve) => {
    const file = input.files && input.files[0];
    if (!file) return resolve('');
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.readAsDataURL(file);
  });
}
async function subirFotoGaleria() {
  setOcupado(true, 'Leyendo imágenes...', 'Preparando archivos para envío');
  const frente = await leerArchivoBase64($('foto-frente'));
  const lado = await leerArchivoBase64($('foto-lado'));
  const atras = await leerArchivoBase64($('foto-atras'));
  setOcupado(false);
  if (!frente) { $('foto-msg').textContent = 'Debes seleccionar al menos la foto de frente.'; return; }
  try {
    const d = await apiConAviso('/api/admin/galeria', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id_servicio: Number($('foto-srv').value), descripcion: $('foto-desc').value.trim(),
        doc_frente: frente, doc_lado: lado, doc_atras: atras
      })
    }, 'Subiendo fotos...', 'Guardando galería en Neon PostgreSQL');
    $('foto-msg').textContent = d.message;
    $('foto-desc').value = ''; $('foto-frente').value = ''; $('foto-lado').value = ''; $('foto-atras').value = '';
    await cargarTodo();
  } catch (e) { $('foto-msg').textContent = e.message; }
}
async function eliminarFotoGaleria(id) {
  if (!confirm('¿Eliminar esta foto de la galería?')) return;
  try {
    const d = await apiConAviso(`/api/admin/galeria/${id}`, { method: 'DELETE' }, 'Eliminando foto...', 'Borrando registro en Neon');
    $('foto-msg').textContent = d.message;
    await cargarTodo();
  } catch (e) { $('foto-msg').textContent = e.message; }
}

/* --- Informes --- */
async function cargarInforme(modo) {
  const desde = $('inf-desde').value, hasta = $('inf-hasta').value;
  try {
    const d = await apiConAviso(`/api/admin/informes?modo=${modo}&desde=${encodeURIComponent(desde)}&hasta=${encodeURIComponent(hasta)}`, {}, 'Generando informe...', modo === 'EMPLEADO' ? 'Agrupando movimiento por empleado' : 'Ordenando movimiento por horas');
    $('inf-resumen').textContent = `Citas: ${d.total_citas} | Atendidas: ${d.total_atendidas} | Total: $${Number(d.total_monto).toFixed(2)}`;
    if (!d.rows.length) { $('inf-contenedor').innerHTML = '<p style="color:var(--muted)">Sin movimientos en ese rango.</p>'; return; }
    $('inf-contenedor').innerHTML = `<table>
      <thead><tr><th>Fecha</th><th>Hora</th><th>Empleado</th><th>Cliente</th><th>Servicio</th><th>Estado</th><th>Precio</th></tr></thead>
      <tbody>${d.rows.map(r => `<tr>
        <td>${esc(r.fecha)}</td><td>${esc(r.hora)}</td><td>${esc(r.empleado)}</td>
        <td>${esc(r.cliente)}</td><td>${esc(r.servicio)}</td>
        <td class="${r.atendido==='SI'?'badge-si':'badge-no'}">${r.atendido}</td>
        <td>$${Number(r.precio).toFixed(2)}</td>
      </tr>`).join('')}</tbody>
    </table>`;
  } catch (e) { $('inf-resumen').textContent = e.message; }
}

/* --- Gestión de Usuarios (solo admin) --- */
async function cargarUsuarios() {
  try {
    const d = await apiConAviso('/api/admin/usuarios', {}, 'Cargando usuarios...', 'Consultando cuentas en Neon');
    $('tbody-usr').innerHTML = (d.usuarios || []).map(u => `
      <tr>
        <td>${u.id_usuario}</td>
        <td>${esc(u.usuario)}</td>
        <td>${esc(u.rol)}</td>
        <td class="${u.activo==='SI'?'badge-si':'badge-no'}">${u.activo}</td>
        <td style="white-space:nowrap">
          <button class="tab" onclick="editarUsuario(${u.id_usuario},'${esc(u.usuario)}','${esc(u.rol)}','${esc(u.activo)}')">Editar</button>
          <button class="tab" style="background:#7f1d1d;color:#fff" onclick="eliminarUsuario(${u.id_usuario},'${esc(u.usuario)}')">Eliminar</button>
        </td>
      </tr>`).join('');
  } catch (e) { $('usr-msg').textContent = e.message; }
}
function editarUsuario(id, usuario, rol, activo) {
  $('usr-id').value = id;
  $('usr-nombre').value = usuario;
  $('usr-clave').value = '';
  $('usr-rol').value = rol;
  $('usr-activo').value = activo;
  $('usr-msg').textContent = `Editando usuario: ${usuario}`;
}
function limpiarFormUsuario() {
  $('usr-id').value = '';
  $('usr-nombre').value = '';
  $('usr-clave').value = '';
  $('usr-rol').value = 'ADMIN';
  $('usr-activo').value = 'SI';
  $('usr-msg').textContent = '';
}
async function guardarUsuario() {
  const id = $('usr-id').value;
  const payload = {
    usuario: $('usr-nombre').value.trim(),
    clave: $('usr-clave').value,
    rol: $('usr-rol').value,
    activo: $('usr-activo').value
  };
  try {
    const d = id
      ? await apiConAviso(`/api/admin/usuarios/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }, 'Actualizando usuario...', 'Guardando cambios en Neon')
      : await apiConAviso('/api/admin/usuarios', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }, 'Creando usuario...', 'Encriptando clave y guardando en Neon');
    $('usr-msg').textContent = d.message;
    limpiarFormUsuario();
    await cargarUsuarios();
  } catch (e) { $('usr-msg').textContent = e.message; }
}
async function eliminarUsuario(id, nombre) {
  if (!confirm(`¿Eliminar al usuario "${nombre}"?`)) return;
  try {
    const d = await apiConAviso(`/api/admin/usuarios/${id}`, { method: 'DELETE' }, 'Eliminando usuario...', 'Borrando cuenta en Neon');
    $('usr-msg').textContent = d.message;
    await cargarUsuarios();
  } catch (e) { $('usr-msg').textContent = e.message; }
}
</script>
</body>
</html>
"""


@mant_bp.route("/mantenimiento")
def pagina_mantenimiento():
    """
    - ¿PARA QUÉ ES?: Mostrar la página principal de mantenimiento en el navegador.
    - ¿QUÉ HACE?: Primero verifica que la tabla usuarios_admin exista y luego
      entrega el código HTML completo con el login y las pestañas.
    - ¿QUÉ RETORNA?: La página web de mantenimiento lista para usar (HTTP 200).
    """
    inicializar_tabla_admin()
    return render_template_string(MANT_HTML)


@mant_bp.route("/api/admin/login", methods=["POST"])
@handle_db_errors
def admin_login():
    """
    - ¿PARA QUÉ ES?: Validar el usuario y contraseña cuando alguien intenta entrar.
    - ¿QUÉ HACE?: Busca al usuario activo en Neon y compara la clave usando
      check_password_hash. Si es 'admin' con 'admin123', marca la sesión como
      superadmin para mostrar la pestaña 6 (Usuarios).
    - ¿QUÉ RETORNA?: JSON con ok=True, rol e is_superadmin, o error 401 si falla.
    """
    inicializar_tabla_admin()
    payload = request.get_json(force=True) or {}
    usuario = (payload.get("usuario") or "").strip()
    clave = payload.get("clave") or ""
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT clave_hash, rol FROM usuarios_admin WHERE usuario = %s AND UPPER(COALESCE(activo,'SI')) = 'SI'",
            (usuario,),
        )
        row = cur.fetchone()
    finally:
        conn.close()
    if not row or not check_password_hash(row[0], clave):
        return jsonify({"ok": False, "error": "Usuario o contraseña incorrectos"}), 401
    session["admin_ok"] = True
    session["admin_user"] = usuario
    session["is_superadmin"] = (usuario == "admin" and clave == "admin123")
    return jsonify({"ok": True, "usuario": usuario, "rol": row[1], "is_superadmin": session["is_superadmin"]})


@mant_bp.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    """
    - ¿PARA QUÉ ES?: Cerrar la sesión del administrador.
    - ¿QUÉ HACE?: Borra todos los datos guardados en `session`.
    - ¿QUÉ RETORNA?: JSON confirmando que la sesión se cerró (ok=True).
    """
    session.clear()
    return jsonify({"ok": True})


@mant_bp.route("/api/admin/resumen", methods=["GET"])
@requerir_admin
@handle_db_errors
def admin_resumen():
    """
    - ¿PARA QUÉ ES?: Traer toda la información necesaria para llenar el panel al entrar.
    - ¿QUÉ HACE?: Consulta en Neon las tablas empleado, area, servicio,
      empleado_servicio y galeria.
    - ¿QUÉ RETORNA?: Un JSON con las 5 listas listas para mostrarse en las tablas.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC")
        empleados = [{"id_empleado": r[0], "nombres": r[1], "apellidos": r[2]} for r in cur.fetchall()]

        cur.execute("SELECT id_area, nom_area, nom_departamento FROM area ORDER BY nom_area ASC")
        areas = [{"id_area": r[0], "nom_area": r[1], "nom_departamento": r[2]} for r in cur.fetchall()]

        cur.execute("""
            SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio, COALESCE(a.nom_area, 'Sin área')
            FROM servicio s LEFT JOIN area a ON s.id_area = a.id_area
            ORDER BY s.nom_servicio ASC
        """)
        servicios = [{"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2], "precio": float(r[3] or 0), "nom_area": r[4]} for r in cur.fetchall()]

        cur.execute("""
            SELECT es.id_empleado, es.id_servicio, e.nombres || ' ' || e.apellidos, s.nom_servicio, COALESCE(es.activo,'SI')
            FROM empleado_servicio es
            JOIN empleado e ON es.id_empleado = e.id_empleado
            JOIN servicio s ON es.id_servicio = s.id_servicio
            ORDER BY e.nombres ASC, s.nom_servicio ASC
        """)
        asignaciones = [{"id_empleado": r[0], "id_servicio": r[1], "empleado": r[2], "servicio": r[3], "activo": r[4].upper()} for r in cur.fetchall()]

        cur.execute("""
            SELECT g.id_galeria, s.nom_servicio, COALESCE(g.descripcion, ''), COALESCE(g.fecha::text, ''), COALESCE(g.activo, 'SI')
            FROM galeria g
            JOIN servicio s ON g.id_servicio = s.id_servicio
            ORDER BY g.id_galeria DESC
        """)
        galeria = [{"id_galeria": r[0], "servicio": r[1], "descripcion": r[2], "fecha": r[3], "activo": r[4].upper()} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({
        "ok": True,
        "empleados": empleados,
        "areas": areas,
        "servicios": servicios,
        "asignaciones": asignaciones,
        "galeria": galeria,
    })


@mant_bp.route("/api/admin/empleados", methods=["POST"])
@requerir_admin
@handle_db_errors
def crear_empleado():
    """
    - ¿PARA QUÉ ES?: Registrar un nuevo empleado.
    - ¿QUÉ HACE?: Toma nombres y apellidos enviados por el formulario y los inserta en la tabla `empleado`.
    - ¿QUÉ RETORNA?: JSON confirmando que se guardó o error 400 si faltan datos.
    """
    p = request.get_json(force=True) or {}
    n, a = (p.get("nombres") or "").strip(), (p.get("apellidos") or "").strip()
    if not n or not a:
        return jsonify({"ok": False, "error": "Nombres y apellidos son obligatorios"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO empleado (nombres, apellidos) VALUES (%s, %s)", (n, a))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Empleado registrado"})


@mant_bp.route("/api/admin/empleados/<int:id_emp>", methods=["PUT"])
@requerir_admin
@handle_db_errors
def editar_empleado(id_emp):
    """
    - ¿PARA QUÉ ES?: Cambiar el nombre o apellido de un empleado ya registrado.
    - ¿QUÉ HACE?: Actualiza el registro en `empleado` que coincida con `id_emp`.
    - ¿QUÉ RETORNA?: JSON confirmando la actualización.
    """
    p = request.get_json(force=True) or {}
    n, a = (p.get("nombres") or "").strip(), (p.get("apellidos") or "").strip()
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE empleado SET nombres = %s, apellidos = %s WHERE id_empleado = %s", (n, a, id_emp))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Empleado actualizado"})


@mant_bp.route("/api/admin/empleados/<int:id_emp>", methods=["DELETE"])
@requerir_admin
@handle_db_errors
def eliminar_empleado(id_emp):
    """
    - ¿PARA QUÉ ES?: Borrar un empleado de la base de datos.
    - ¿QUÉ HACE?: Primero verifica si tiene citas en `servicios_agendados`. Si no
      tiene, borra sus asignaciones de servicios y luego al empleado.
    - ¿QUÉ RETORNA?: JSON confirmando el borrado o error 409 si tiene historial.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_empleado = %s", (id_emp,))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "No se puede eliminar: el empleado tiene citas en el historial."}), 409
        cur.execute("DELETE FROM empleado_servicio WHERE id_empleado = %s", (id_emp,))
        cur.execute("DELETE FROM empleado WHERE id_empleado = %s", (id_emp,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Empleado eliminado"})


@mant_bp.route("/api/admin/areas", methods=["POST"])
@requerir_admin
@handle_db_errors
def crear_area():
    """
    - ¿PARA QUÉ ES?: Crear un área o departamento de trabajo.
    - ¿QUÉ HACE?: Guarda el nombre del área y su departamento en la tabla `area`.
    - ¿QUÉ RETORNA?: JSON confirmando la creación.
    """
    p = request.get_json(force=True) or {}
    nom, dep = (p.get("nom_area") or "").strip(), (p.get("nom_departamento") or "").strip()
    if not nom:
        return jsonify({"ok": False, "error": "El nombre del área es obligatorio"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO area (nom_area, nom_departamento) VALUES (%s, %s)", (nom, dep))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Área creada"})


@mant_bp.route("/api/admin/servicios", methods=["POST"])
@requerir_admin
@handle_db_errors
def crear_servicio():
    """
    - ¿PARA QUÉ ES?: Agregar un nuevo servicio al catálogo.
    - ¿QUÉ HACE?: Inserta área, nombre, estilo y precio en la tabla `servicio`.
    - ¿QUÉ RETORNA?: JSON confirmando que el servicio fue creado.
    """
    p = request.get_json(force=True) or {}
    nom = (p.get("nom_servicio") or "").strip()
    estilo = (p.get("estilo") or "").strip()
    id_area = p.get("id_area")
    precio = float(p.get("precio") or 0)
    if not nom or not id_area:
        return jsonify({"ok": False, "error": "Área y nombre de servicio son obligatorios"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO servicio (id_area, nom_servicio, estilo, precio) VALUES (%s, %s, %s, %s)",
            (int(id_area), nom, estilo, precio),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Servicio creado"})


@mant_bp.route("/api/admin/servicios/<int:id_srv>", methods=["DELETE"])
@requerir_admin
@handle_db_errors
def eliminar_servicio(id_srv):
    """
    - ¿PARA QUÉ ES?: Borrar un servicio del catálogo.
    - ¿QUÉ HACE?: Comprueba que no tenga citas ni fotos en la galería; si está
      libre, elimina sus asignaciones y luego el servicio.
    - ¿QUÉ RETORNA?: JSON confirmando el borrado o error 409 si está en uso.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_servicio = %s", (id_srv,))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "No se puede borrar: tiene citas registradas."}), 409
        cur.execute("SELECT COUNT(*) FROM galeria WHERE id_servicio = %s", (id_srv,))
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "No se puede borrar: tiene fotos en galería."}), 409
        cur.execute("DELETE FROM empleado_servicio WHERE id_servicio = %s", (id_srv,))
        cur.execute("DELETE FROM servicio WHERE id_servicio = %s", (id_srv,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Servicio eliminado"})


@mant_bp.route("/api/admin/asignaciones", methods=["POST"])
@requerir_admin
@handle_db_errors
def asignar_servicio():
    """
    - ¿PARA QUÉ ES?: Indicar qué empleado realiza qué servicio.
    - ¿QUÉ HACE?: Crea la relación en `empleado_servicio` o, si ya existía, la reactiva ('SI').
    - ¿QUÉ RETORNA?: JSON confirmando la asignación.
    """
    p = request.get_json(force=True) or {}
    ie, isv = int(p.get("id_empleado")), int(p.get("id_servicio"))
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM empleado_servicio WHERE id_empleado = %s AND id_servicio = %s", (ie, isv))
        if cur.fetchone()[0] > 0:
            cur.execute("UPDATE empleado_servicio SET activo = 'SI' WHERE id_empleado = %s AND id_servicio = %s", (ie, isv))
        else:
            cur.execute("INSERT INTO empleado_servicio (id_empleado, id_servicio, activo) VALUES (%s, %s, 'SI')", (ie, isv))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Asignación activada"})


@mant_bp.route("/api/admin/asignaciones/toggle", methods=["POST"])
@requerir_admin
@handle_db_errors
def toggle_asignacion():
    """
    - ¿PARA QUÉ ES?: Encender o apagar una asignación sin borrarla.
    - ¿QUÉ HACE?: Cambia el campo `activo` de 'SI' a 'NO' (o viceversa).
    - ¿QUÉ RETORNA?: JSON con el nuevo estado (`activo`).
    """
    p = request.get_json(force=True) or {}
    ie, isv = int(p.get("id_empleado")), int(p.get("id_servicio"))
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT activo FROM empleado_servicio WHERE id_empleado = %s AND id_servicio = %s", (ie, isv))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Asignación no encontrada"}), 404
        nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
        cur.execute("UPDATE empleado_servicio SET activo = %s WHERE id_empleado = %s AND id_servicio = %s", (nuevo, ie, isv))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "activo": nuevo})


@mant_bp.route("/api/admin/galeria", methods=["POST"])
@requerir_admin
@handle_db_errors
def subir_galeria():
    """
    - ¿PARA QUÉ ES?: Guardar nuevas fotos de un servicio en la galería.
    - ¿QUÉ HACE?: Recibe las imágenes en formato Base64 (frente, lado y atrás)
      junto con una descripción y la fecha actual, y las inserta en `galeria`.
    - ¿QUÉ RETORNA?: JSON confirmando que las fotos fueron guardadas.
    """
    p = request.get_json(force=True) or {}
    id_srv = int(p.get("id_servicio"))
    frente = p.get("doc_frente") or ""
    lado = p.get("doc_lado") or ""
    atras = p.get("doc_atras") or ""
    desc = (p.get("descripcion") or "").strip()
    hoy = datetime.date.today().strftime("%Y-%m-%d")
    if not frente:
        return jsonify({"ok": False, "error": "Falta la foto de frente"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO galeria (id_servicio, doc_frente, doc_lado, doc_atras, descripcion, fecha, activo)
            VALUES (%s, %s, %s, %s, %s, %s, 'SI')
            """,
            (id_srv, frente, lado, atras, desc, hoy),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Fotos guardadas en la galería"})


@mant_bp.route("/api/admin/galeria/<int:id_gal>", methods=["DELETE"])
@requerir_admin
@handle_db_errors
def eliminar_galeria(id_gal):
    """
    - ¿PARA QUÉ ES?: Eliminar una entrada de fotos de la galería.
    - ¿QUÉ HACE?: Borra de la tabla `galeria` el registro con el `id_gal` indicado.
    - ¿QUÉ RETORNA?: JSON confirmando que la foto fue eliminada.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM galeria WHERE id_galeria = %s", (id_gal,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Foto eliminada de la galería"})


@mant_bp.route("/api/admin/informes", methods=["GET"])
@requerir_admin
@handle_db_errors
def admin_informes():
    """
    - ¿PARA QUÉ ES?: Consultar el historial de citas y dinero entre dos fechas.
    - ¿QUÉ HACE?: Filtra las citas entre `desde` y `hasta` y las ordena por horas
      (HORAS) o agrupadas por empleado (EMPLEADO), calculando los totales.
    - ¿QUÉ RETORNA?: JSON con las filas encontradas y el resumen de totales.
    """
    modo = (request.args.get("modo") or "HORAS").upper()
    hoy = datetime.date.today().strftime("%Y-%m-%d")
    desde = (request.args.get("desde") or hoy).strip()
    hasta = (request.args.get("hasta") or hoy).strip()
    orden = (
        "ORDER BY e.nombres ASC, e.apellidos ASC, a.fecha_reserva ASC, sa.hora ASC"
        if modo == "EMPLEADO"
        else "ORDER BY a.fecha_reserva ASC, sa.hora ASC, e.nombres ASC"
    )
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT a.fecha_reserva, sa.hora, e.nombres || ' ' || e.apellidos,
                   c.nombre_apellido, s.nom_servicio, COALESCE(sa.atendido,'NO'), sa.precio
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            JOIN empleado e ON sa.id_empleado = e.id_empleado
            JOIN cliente c ON a.id_cliente = c.id_cliente
            JOIN servicio s ON sa.id_servicio = s.id_servicio
            WHERE a.fecha_reserva BETWEEN %s AND %s
            {orden}
            """,
            (desde, hasta),
        )
        rows = [
            {
                "fecha": str(r[0]), "hora": r[1], "empleado": r[2], "cliente": r[3],
                "servicio": r[4], "atendido": (r[5] or "NO").upper(), "precio": float(r[6] or 0),
            }
            for r in cur.fetchall()
        ]
    finally:
        conn.close()
    total_atendidas = sum(1 for r in rows if r["atendido"] == "SI")
    total_monto = sum(r["precio"] for r in rows)
    return jsonify({
        "ok": True, "modo": modo, "desde": desde, "hasta": hasta,
        "rows": rows, "total_citas": len(rows),
        "total_atendidas": total_atendidas, "total_monto": total_monto,
    })


# --- GESTIÓN DE USUARIOS (SOLO SUPERADMIN: admin / admin123) ---

@mant_bp.route("/api/admin/usuarios", methods=["GET"])
@requerir_superadmin
@handle_db_errors
def listar_usuarios():
    """
    - ¿PARA QUÉ ES?: Ver la lista de usuarios que pueden entrar a mantenimiento.
    - ¿QUÉ HACE?: Consulta id_usuario, usuario, rol y activo en `usuarios_admin`
      (sin enviar las contraseñas por seguridad).
    - ¿QUÉ RETORNA?: JSON con la lista `usuarios`.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_usuario, usuario, COALESCE(rol,'ADMIN'), COALESCE(activo,'SI') FROM usuarios_admin ORDER BY id_usuario ASC")
        usuarios = [
            {"id_usuario": r[0], "usuario": r[1], "rol": r[2], "activo": r[3].upper()}
            for r in cur.fetchall()
        ]
    finally:
        conn.close()
    return jsonify({"ok": True, "usuarios": usuarios})


@mant_bp.route("/api/admin/usuarios", methods=["POST"])
@requerir_superadmin
@handle_db_errors
def crear_usuario():
    """
    - ¿PARA QUÉ ES?: Crear un nuevo usuario para mantenimiento con clave segura.
    - ¿QUÉ HACE?: Toma el nombre de usuario y contraseña, encripta la contraseña
      con `generate_password_hash` y guarda todo en `usuarios_admin`.
    - ¿QUÉ RETORNA?: JSON confirmando que el usuario fue creado.
    """
    p = request.get_json(force=True) or {}
    usr = (p.get("usuario") or "").strip()
    pwd = p.get("clave") or ""
    rol = (p.get("rol") or "ADMIN").strip().upper()
    activo = "SI" if (p.get("activo") or "SI").upper() == "SI" else "NO"
    if not usr or not pwd:
        return jsonify({"ok": False, "error": "Usuario y contraseña son obligatorios"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO usuarios_admin (usuario, clave_hash, rol, activo) VALUES (%s, %s, %s, %s)",
            (usr, generate_password_hash(pwd), rol, activo),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": f"Usuario '{usr}' creado correctamente"})


@mant_bp.route("/api/admin/usuarios/<int:id_usr>", methods=["PUT"])
@requerir_superadmin
@handle_db_errors
def modificar_usuario(id_usr):
    """
    - ¿PARA QUÉ ES?: Modificar un usuario existente.
    - ¿QUÉ HACE?: Actualiza usuario, rol y estado activo. Si el campo `clave` no
      está vacío, también encripta y reemplaza su contraseña.
    - ¿QUÉ RETORNA?: JSON confirmando la actualización.
    """
    p = request.get_json(force=True) or {}
    usr = (p.get("usuario") or "").strip()
    pwd = p.get("clave") or ""
    rol = (p.get("rol") or "ADMIN").strip().upper()
    activo = "SI" if (p.get("activo") or "SI").upper() == "SI" else "NO"
    if not usr:
        return jsonify({"ok": False, "error": "El nombre de usuario es obligatorio"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        if pwd:
            cur.execute(
                "UPDATE usuarios_admin SET usuario = %s, clave_hash = %s, rol = %s, activo = %s WHERE id_usuario = %s",
                (usr, generate_password_hash(pwd), rol, activo, id_usr),
            )
        else:
            cur.execute(
                "UPDATE usuarios_admin SET usuario = %s, rol = %s, activo = %s WHERE id_usuario = %s",
                (usr, rol, activo, id_usr),
            )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": f"Usuario '{usr}' actualizado"})


@mant_bp.route("/api/admin/usuarios/<int:id_usr>", methods=["DELETE"])
@requerir_superadmin
@handle_db_errors
def eliminar_usuario(id_usr):
    """
    - ¿PARA QUÉ ES?: Eliminar un usuario de la tabla `usuarios_admin`.
    - ¿QUÉ HACE?: Impide borrar al usuario principal 'admin' para evitar quedar
      bloqueado fuera del sistema; para cualquier otro, lo elimina de Neon.
    - ¿QUÉ RETORNA?: JSON confirmando el borrado o error 400 si intentas borrar a 'admin'.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT usuario FROM usuarios_admin WHERE id_usuario = %s", (id_usr,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Usuario no encontrado"}), 404
        if row[0] == "admin":
            return jsonify({"ok": False, "error": "No se puede eliminar al usuario principal 'admin'."}), 400
        cur.execute("DELETE FROM usuarios_admin WHERE id_usuario = %s", (id_usr,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Usuario eliminado"})


# Permite ejecutar mantenimiento.py de forma independiente si se desea
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-render")
app.register_blueprint(mant_bp)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8001)), debug=False)
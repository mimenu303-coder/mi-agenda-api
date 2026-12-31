import datetime
import os
from flask import Flask, jsonify, render_template_string, request
import psycopg2

app = Flask(__name__)

# Lee la conexión a Neon desde las variables de entorno de Render.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - FUNCION: normalizar_url_neon
    - PROCESO: Limpia parámetros incompatibles (como channel_binding) y garantiza
      que la cadena tenga sslmode=require para conectarse con cifrado a Neon.
    - RESULTADO: Devuelve una URL de conexión PostgreSQL lista para psycopg2.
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
    - PROCESO: Valida que exista DATABASE_URL y abre una conexión SSL hacia
      la base de datos Neon PostgreSQL.
    - RESULTADO: Devuelve un objeto de conexión activo para ejecutar consultas SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


def normalizar_imagen_src(valor):
    """
    - FUNCION: normalizar_imagen_src
    - PROCESO: Revisa si una imagen guardada en Neon es URL, data-URI, base64
      largo o nombre de archivo en /static.
    - RESULTADO: Devuelve una ruta válida para usar en la etiqueta <img src="...">
      o una cadena vacía si no hay imagen.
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
    - PROCESO: Consulta en Neon si el empleado ya tiene una cita reservada en la
      misma fecha y hora (opcionalmente excluyendo una cita al editar).
    - RESULTADO: Devuelve True si está ocupado o False si está libre.
    """
    if excluir is not None:
        cur.execute(
            """SELECT COUNT(*) FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
                 AND sa.id_ser_agen <> %s""",
            (id_emp, fecha, hora, excluir),
        )
    else:
        cur.execute(
            """SELECT COUNT(*) FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s""",
            (id_emp, fecha, hora),
        )
    return cur.fetchone()[0] > 0


MENU_HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BAR SAP — Menú Principal</title>
  <style>
    :root{
      --bg-main:#070605;--bg-card:#16120E;--bg-card-alt:#1E1813;--bg-input:#241D16;
      --fg:#F8FAFC;--fg-sec:#C7B9A5;--accent:#F59E0B;--accent-bright:#FDE68A;
      --accent2:#D97706;--ok:#22C55E;--warn:#FBBF24;--danger:#DC2626;
      --border:rgba(245,158,11,0.35);
    }
    *{box-sizing:border-box}
    body{
      margin:0;padding:16px;min-height:100vh;display:flex;justify-content:center;
      background:radial-gradient(circle at top,#1b130b 0%,var(--bg-main) 70%);
      color:var(--fg);font-family:system-ui,-apple-system,sans-serif;
    }
    .shell{width:100%;max-width:520px}
    .top-bar{
      display:flex;justify-content:space-between;align-items:center;
      background:#0e0b09;border:1px solid var(--border);border-radius:12px;
      padding:10px 14px;margin-bottom:14px;font-size:12px;
    }
    .pill{background:var(--bg-card);color:var(--accent);border:1px solid var(--border);padding:3px 9px;border-radius:999px;font-weight:800;font-size:10px}
    /* Menú destacado con FOCO en la Opción 2 */
    .menu-grid{display:grid;grid-template-columns:1fr;gap:10px;margin-bottom:16px}
    .menu-card{
      width:100%;text-align:left;border-radius:14px;padding:13px 15px;cursor:pointer;
      background:var(--bg-card);color:var(--fg);border:1px solid var(--border);
      display:flex;justify-content:space-between;align-items:center;transition:0.15s;
    }
    .menu-card .num{font-size:11px;font-weight:900;letter-spacing:0.8px;text-transform:uppercase;color:var(--fg-sec)}
    .menu-card .title{font-size:16px;font-weight:900;margin-top:2px}
    .menu-card .desc{font-size:12px;color:var(--fg-sec);margin-top:2px}
    .menu-card.foco{
      background:linear-gradient(135deg,#3b2507 0%,#1d1409 100%);
      border:2px solid var(--accent-bright);
      box-shadow:0 0 0 3px rgba(245,158,11,0.22),0 12px 26px rgba(0,0,0,0.5);
      transform:scale(1.01);
    }
    .menu-card.foco .num{color:var(--accent-bright)}
    .menu-card.foco .title{color:#fff}
    .menu-card.op1{border-left:5px solid var(--accent)}
    .menu-card.op3{border-left:5px solid var(--accent2)}
    .menu-card.activa-tab{outline:2px solid var(--ok)}
    .panel{
      background:var(--bg-card);border:1px solid var(--border);border-radius:16px;padding:16px;
    }
    .filter-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
    select,input{
      background:var(--bg-input);color:var(--fg);border:1px solid var(--border);
      border-radius:10px;padding:8px 10px;font-size:13px;
    }
    .btn{
      background:var(--accent);color:#070605;border:none;border-radius:10px;
      padding:9px 12px;font-weight:800;cursor:pointer;font-size:13px;
    }
    .btn.sec{background:var(--bg-input);color:var(--accent-bright);border:1px solid var(--border)}
    .btn.danger{background:var(--danger);color:#fff}
    .cita{
      background:#3b2808;color:#fde68a;border-radius:12px;padding:10px 12px;
      margin-bottom:8px;display:flex;gap:10px;align-items:center;cursor:pointer;
    }
    .cita.atendida{background:#143622;color:#86efac}
    .cita-body{flex:1;min-width:0}
    .cita-top{display:flex;justify-content:space-between;font-weight:800;font-size:13px}
    .cita-sub{font-size:11px;opacity:0.92;margin-top:2px}
    .slot{
      background:var(--bg-card-alt);color:var(--fg-sec);border:1px dashed rgba(245,158,11,0.3);
      border-radius:10px;padding:8px 12px;margin-bottom:6px;display:flex;justify-content:space-between;
      font-size:12px;cursor:pointer;
    }
    .emp-hdr{
      background:#2a1f12;color:var(--accent-bright);border:1px solid var(--border);
      border-radius:9px;padding:7px 10px;font-size:12px;font-weight:800;margin:8px 0 6px;
    }
    .resumen{margin-top:12px;padding-top:10px;border-top:1px solid var(--border);font-size:13px;font-weight:800;color:var(--accent-bright)}
    .gal-img{width:100%;max-height:300px;object-fit:cover;border-radius:12px;border:1px solid var(--border);cursor:pointer}
    .gal-box{padding:28px;text-align:center;background:var(--bg-card-alt);border-radius:12px;color:var(--fg-sec)}
    .campo{margin-bottom:10px}
    .campo label{display:block;font-size:12px;color:var(--fg-sec);margin-bottom:4px;font-weight:700}
    .campo input,.campo select{width:100%}
    .modal{position:fixed;inset:0;background:rgba(0,0,0,0.78);display:none;align-items:center;justify-content:center;padding:14px;z-index:50}
    .modal.open{display:flex}
    .modal-caja{width:100%;max-width:410px;background:var(--bg-card);border:1px solid var(--accent);border-radius:16px;padding:16px;max-height:90vh;overflow-y:auto}
    .msg{margin-top:10px;font-size:13px;color:#86efac;white-space:pre-wrap}
    a.volver{display:inline-block;margin-top:12px;color:var(--accent-bright);font-size:13px}
  </style>
</head>
<body>
<div class="shell">
  <div class="top-bar">
    <span id="estado-cliente">● Invitado · Sin sesión activa</span>
    <span class="pill">NEON DB</span>
  </div>

  <!-- MENÚ PRINCIPAL: las 3 opciones destacan, con FOCO en Opción 2 -->
  <div class="menu-grid">
    <button id="tab-op2" class="menu-card foco activa-tab" onclick="activarOpcion(2)">
      <div>
        <div class="num">★ Opción 2 · Foco del Menú</div>
        <div class="title">📋 Informe de Agenda</div>
        <div class="desc">Ver movimiento del día, atender, agendar, editar o borrar citas</div>
      </div>
      <span class="pill">MOVIMIENTO</span>
    </button>

    <button id="tab-op1" class="menu-card op1" onclick="activarOpcion(1)">
      <div>
        <div class="num">Opción 1</div>
        <div class="title">📝 Registrarse</div>
        <div class="desc">Crear cuenta de cliente en Neon PostgreSQL</div>
      </div>
      <span class="pill">ALTA</span>
    </button>

    <button id="tab-op3" class="menu-card op3" onclick="activarOpcion(3)">
      <div>
        <div class="num">Opción 3</div>
        <div class="title">🖼 Galería / Revista</div>
        <div class="desc">Carrusel de vistas (frente, lado, atrás) con pausa</div>
      </div>
      <span class="pill">REVISTA</span>
    </button>
  </div>

  <div id="panel-contenido" class="panel"></div>
  <a class="volver" href="/">← Volver a index.html</a>
</div>

<!-- Modal para agendar cita en un horario libre -->
<div id="modal-agendar" class="modal" onclick="if(event.target===this)cerrarModal('modal-agendar')">
  <div class="modal-caja">
    <h3 id="ag-titulo" style="margin:0 0 10px;color:var(--accent-bright)">📅 Agendar Cita</h3>
    <div class="campo"><label>Cliente *</label><select id="ag-cliente"></select></div>
    <div class="campo"><label>Área</label><select id="ag-area" onchange="cargarServiciosArea()"></select></div>
    <div class="campo"><label>Servicio *</label><select id="ag-servicio"></select></div>
    <div class="filter-row">
      <button class="btn" onclick="confirmarAgendar()">✅ Guardar cita</button>
      <button class="btn sec" onclick="cerrarModal('modal-agendar')">Cancelar</button>
    </div>
  </div>
</div>

<!-- Modal para editar o eliminar una cita existente -->
<div id="modal-editar" class="modal" onclick="if(event.target===this)cerrarModal('modal-editar')">
  <div class="modal-caja">
    <h3 id="ed-cliente" style="margin:0 0 10px;color:var(--accent-bright)">👤 Editar Cita</h3>
    <div class="campo"><label>Fecha</label><input id="ed-fecha" type="date" /></div>
    <div class="campo"><label>Hora</label><input id="ed-hora" type="text" /></div>
    <div class="campo"><label>Servicio</label><select id="ed-servicio" onchange="onCambiarServEd()"></select></div>
    <div class="campo"><label>Empleado</label><select id="ed-empleado"></select></div>
    <div class="campo"><label>Precio ($)</label><input id="ed-precio" type="text" /></div>
    <div class="campo"><label><input id="ed-atendida" type="checkbox" /> Marcar como ATENDIDA</label></div>
    <div class="filter-row">
      <button class="btn" onclick="guardarEdicion()">💾 Guardar</button>
      <button class="btn danger" onclick="borrarCita()">🗑 Eliminar</button>
      <button class="btn sec" onclick="cerrarModal('modal-editar')">Cerrar</button>
    </div>
  </div>
</div>

<script>
const st = {
  opcion: 2,
  cliente: null,
  fecha: new Date().toISOString().slice(0, 10),
  orden: 'HORA',
  soloAtendidas: false,
  verPrecios: true,
  agFecha: '',
  agHora: '',
  edId: null,
  edServicios: [],
  edEmpActual: null,
  galItems: [],
  galIdx: 0,
  viewIdx: 0,
  pausado: false,
  timer: null
};

const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
function limpiarTimer(){ if (st.timer) { clearTimeout(st.timer); st.timer = null; } }
function abrirModal(id){ document.getElementById(id).classList.add('open'); }
function cerrarModal(id){ document.getElementById(id).classList.remove('open'); }
function pintarEstadoCliente(){
  const el = document.getElementById('estado-cliente');
  el.textContent = st.cliente ? `● Cliente: ${st.cliente.nombre}` : '● Invitado · Sin sesión activa';
}

function activarOpcion(num){
  limpiarTimer();
  st.opcion = num;
  [1, 2, 3].forEach(n => {
    document.getElementById(`tab-op${n}`).classList.toggle('activa-tab', n === num);
  });
  if (num === 1) renderOpcion1Registro();
  if (num === 2) renderOpcion2Agenda();
  if (num === 3) renderOpcion3Galeria();
}

/* ── OPCIÓN 1: REGISTRARSE ───────────────────────────────────────────── */
function renderOpcion1Registro(){
  document.getElementById('panel-contenido').innerHTML = `
    <h3 style="margin:0 0 8px;color:var(--accent-bright)">Opción 1 · Registro de Cliente</h3>
    <form id="form-reg">
      <div class="campo"><label>Celular *</label><input id="reg-cel" required placeholder="0414-0000000" /></div>
      <div class="campo"><label>Alias</label><input id="reg-alias" placeholder="Opcional" /></div>
      <div class="campo"><label>Nombre y Apellido *</label><input id="reg-nom" required placeholder="Carlos Pérez" /></div>
      <div class="campo"><label>Cumpleaños</label><input id="reg-cump" placeholder="15 de Mayo" /></div>
      <button class="btn" type="submit">✅ Crear cuenta en Neon</button>
    </form>
    <div id="reg-msg" class="msg"></div>
  `;
  document.getElementById('form-reg').addEventListener('submit', async (e) => {
    e.preventDefault();
    const msg = document.getElementById('reg-msg');
    msg.textContent = 'Guardando...';
    const r = await fetch('/api/clientes', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        celular: document.getElementById('reg-cel').value.trim(),
        alias: document.getElementById('reg-alias').value.trim(),
        nombre: document.getElementById('reg-nom').value.trim(),
        cumple: document.getElementById('reg-cump').value.trim()
      })
    });
    const d = await r.json();
    if (!r.ok || !d.ok) { msg.textContent = 'Error: ' + (d.error || 'Fallo'); return; }
    st.cliente = d.cliente;
    pintarEstadoCliente();
    msg.textContent = `Cliente #${d.cliente.id} registrado: ${d.cliente.nombre}`;
    e.target.reset();
  });
}

/* ── OPCIÓN 2: INFORME DE AGENDA (FOCO DEL MENÚ) ──────────────────────── */
function diasSiguientes(n=5){
  const out = [], base = new Date();
  for (let i=0;i<n;i++){ const d = new Date(base); d.setDate(base.getDate()+i); out.push(d.toISOString().slice(0,10)); }
  return out;
}
async function renderOpcion2Agenda(){
  const dias = diasSiguientes(5);
  if (!dias.includes(st.fecha)) st.fecha = dias[0];
  document.getElementById('panel-contenido').innerHTML = `
    <h3 style="margin:0 0 8px;color:var(--accent-bright)">Opción 2 · Informe de Agenda (Movimiento)</h3>
    <div class="filter-row">
      <select id="inf-fecha" onchange="st.fecha=this.value;cargarAgenda()">
        ${dias.map(d => `<option value="${d}" ${d===st.fecha?'selected':''}>${d}</option>`).join('')}
      </select>
      <button class="btn sec" onclick="st.orden=st.orden==='HORA'?'EMPLEADO':'HORA';cargarAgenda()">🔀 Orden</button>
      <button class="btn sec" onclick="st.soloAtendidas=!st.soloAtendidas;cargarAgenda()">👁 Atendidas</button>
      <label style="font-size:12px"><input type="checkbox" ${st.verPrecios?'checked':''} onchange="st.verPrecios=this.checked;cargarAgenda()" /> Precios</label>
      <button class="btn" onclick="cargarAgenda()">🔄</button>
    </div>
    <div id="agenda-lista">Cargando movimiento...</div>
    <div id="agenda-resumen" class="resumen"></div>
  `;
  await cargarAgenda();
}
async function cargarAgenda(){
  const r = await fetch(`/api/agenda?fecha=${encodeURIComponent(st.fecha)}`);
  const d = await r.json();
  if (!r.ok || !d.ok) { document.getElementById('agenda-lista').textContent = d.error || 'Error'; return; }
  let rows = d.rows || [];
  if (st.soloAtendidas) rows = rows.filter(x => (x.atendido || 'NO').toUpperCase() === 'SI');
  const fp = v => st.verPrecios ? `$${Number(v||0).toFixed(2)}` : '******';
  let html = '';

  if (st.orden === 'HORA'){
    const porHora = {};
    rows.forEach(x => (porHora[x.hora] = porHora[x.hora] || []).push(x));
    for (let h=8; h<=20; h++){
      const hs = `${String(h).padStart(2,'0')}:00`;
      const cs = porHora[hs] || [];
      if (cs.length){
        cs.forEach(c => {
          const at = (c.atendido||'NO').toUpperCase() === 'SI';
          html += `<div class="cita ${at?'atendida':''}" onclick="abrirEditar(${c.id_ser_agen})">
            <button class="btn sec" onclick="event.stopPropagation();toggleAtendida(${c.id_ser_agen})">${at?'☑':'☐'}</button>
            <div class="cita-body">
              <div class="cita-top"><span>${hs} · RESERVADO</span><span>${esc(c.nom_servicio)}</span></div>
              <div class="cita-sub">👤 ${esc(c.cliente)} · ✂ ${esc(c.empleado)}</div>
            </div>
            <strong>${fp(c.precio)}</strong>
          </div>`;
        });
        html += `<div class="slot" onclick="abrirAgendar('${st.fecha}','${hs}')"><span>↳ [ AGENDAR OTRA ]</span><span>${fp(0)}</span></div>`;
      } else {
        html += `<div class="slot" onclick="abrirAgendar('${st.fecha}','${hs}')"><span><strong>${hs}</strong> · [ DISPONIBLE ]</span><span>${fp(0)}</span></div>`;
      }
    }
  } else {
    const porEmp = {};
    rows.forEach(x => (porEmp[x.empleado] = porEmp[x.empleado] || []).push(x));
    Object.keys(porEmp).sort().forEach(emp => {
      html += `<div class="emp-hdr">👤 ${esc(emp)} (${porEmp[emp].length} cita/s)</div>`;
      porEmp[emp].forEach(c => {
        const at = (c.atendido||'NO').toUpperCase() === 'SI';
        html += `<div class="cita ${at?'atendida':''}" onclick="abrirEditar(${c.id_ser_agen})">
          <button class="btn sec" onclick="event.stopPropagation();toggleAtendida(${c.id_ser_agen})">${at?'☑':'☐'}</button>
          <div class="cita-body">
            <div class="cita-top"><span>${esc(c.hora)} · RESERVADO</span><span>${esc(c.nom_servicio)}</span></div>
            <div class="cita-sub">👤 ${esc(c.cliente)}</div>
          </div>
          <strong>${fp(c.precio)}</strong>
        </div>`;
      });
    });
  }
  document.getElementById('agenda-lista').innerHTML = html || '<div class="slot">Sin movimiento para este filtro</div>';
  const atendidas = rows.filter(x => (x.atendido||'NO').toUpperCase() === 'SI');
  const ing = atendidas.reduce((a,b) => a + Number(b.precio||0), 0);
  document.getElementById('agenda-resumen').textContent = st.verPrecios
    ? `Total agenda: $${Number(d.total_suma||0).toFixed(2)} | Atendidas: ${atendidas.length} ($${ing.toFixed(2)})`
    : `Total agenda: [OCULTO] | Atendidas: ${atendidas.length}`;
}
async function toggleAtendida(id){
  await fetch(`/api/citas/${id}/toggle-atendida`, {method:'POST'});
  await cargarAgenda();
}
async function abrirAgendar(fecha, hora){
  st.agFecha = fecha; st.agHora = hora;
  document.getElementById('ag-titulo').textContent = `📅 ${fecha} · 🕒 ${hora}`;
  const d = await (await fetch('/api/catalogos-agenda')).json();
  document.getElementById('ag-cliente').innerHTML = (d.clientes||[]).map(c => `<option value="${c.id_cliente}">${esc(c.label)}</option>`).join('');
  document.getElementById('ag-area').innerHTML = '<option value="">-- Área --</option>' + (d.areas||[]).map(a => `<option value="${a.id_area}">${esc(a.label)}</option>`).join('');
  document.getElementById('ag-servicio').innerHTML = '';
  abrirModal('modal-agendar');
}
async function cargarServiciosArea(){
  const idArea = document.getElementById('ag-area').value;
  if (!idArea) return;
  const d = await (await fetch(`/api/servicios?id_area=${encodeURIComponent(idArea)}`)).json();
  document.getElementById('ag-servicio').innerHTML = (d.servicios||[]).map(s => `<option value="${s.id_servicio}">${esc(s.label)}</option>`).join('');
}
async function confirmarAgendar(){
  const r = await fetch('/api/agenda', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({
      id_cliente: Number(document.getElementById('ag-cliente').value),
      fecha: st.agFecha, hora: st.agHora,
      id_servicio: Number(document.getElementById('ag-servicio').value)
    })
  });
  const d = await r.json();
  if (!r.ok || !d.ok) { alert(d.error || 'No se pudo agendar'); return; }
  cerrarModal('modal-agendar');
  await cargarAgenda();
}
async function abrirEditar(id){
  st.edId = id;
  const d = await (await fetch(`/api/citas/${id}`)).json();
  const c = d.cita;
  st.edServicios = d.servicios || [];
  st.edEmpActual = c.id_empleado;
  document.getElementById('ed-cliente').textContent = `👤 ${c.cliente} (${c.celular})`;
  document.getElementById('ed-fecha').value = c.fecha_reserva;
  document.getElementById('ed-hora').value = c.hora;
  document.getElementById('ed-precio').value = Number(c.precio||0).toFixed(2);
  document.getElementById('ed-atendida').checked = (c.atendido||'NO').toUpperCase() === 'SI';
  document.getElementById('ed-servicio').innerHTML = st.edServicios.map(s =>
    `<option value="${s.id_servicio}" ${Number(s.id_servicio)===Number(c.id_servicio)?'selected':''}>${esc(s.label)}</option>`
  ).join('');
  await cargarEmpleadosEd(c.id_servicio, c.id_empleado);
  abrirModal('modal-editar');
}
async function cargarEmpleadosEd(idServ, idEmp){
  const d = await (await fetch(`/api/empleados-servicio?id_servicio=${encodeURIComponent(idServ)}`)).json();
  document.getElementById('ed-empleado').innerHTML = (d.empleados||[]).map(e =>
    `<option value="${e.id_empleado}" ${Number(e.id_empleado)===Number(idEmp)?'selected':''}>${esc(e.label)}</option>`
  ).join('');
}
async function onCambiarServEd(){
  const idServ = Number(document.getElementById('ed-servicio').value);
  const found = st.edServicios.find(s => Number(s.id_servicio) === idServ);
  if (found) document.getElementById('ed-precio').value = Number(found.precio||0).toFixed(2);
  await cargarEmpleadosEd(idServ, st.edEmpActual);
}
async function guardarEdicion(){
  const r = await fetch(`/api/citas/${st.edId}`, {
    method:'PUT', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({
      fecha: document.getElementById('ed-fecha').value,
      hora: document.getElementById('ed-hora').value,
      id_servicio: Number(document.getElementById('ed-servicio').value),
      id_empleado: Number(document.getElementById('ed-empleado').value),
      precio: Number(document.getElementById('ed-precio').value),
      atendido: document.getElementById('ed-atendida').checked ? 'SI' : 'NO'
    })
  });
  const d = await r.json();
  if (!r.ok || !d.ok) { alert(d.error || 'Error al guardar'); return; }
  cerrarModal('modal-editar');
  await cargarAgenda();
}
async function borrarCita(){
  if (!confirm('¿Eliminar esta cita?')) return;
  await fetch(`/api/citas/${st.edId}`, {method:'DELETE'});
  cerrarModal('modal-editar');
  await cargarAgenda();
}

/* ── OPCIÓN 3: GALERÍA / REVISTA ─────────────────────────────────────── */
async function renderOpcion3Galeria(){
  document.getElementById('panel-contenido').innerHTML = `
    <h3 style="margin:0 0 8px;color:var(--accent-bright)">Opción 3 · Galería / Revista</h3>
    <div class="filter-row">
      <select id="gal-serv" style="flex:1"><option value="">-- Ver Todos --</option></select>
      <button class="btn" onclick="cargarGaleria()">🔍 Buscar</button>
      <button class="btn sec" onclick="st.pausado=!st.pausado;pintarGaleria()">⏯ Pausa</button>
    </div>
    <div id="gal-visor" class="gal-box">Cargando galería...</div>
    <div id="gal-info" style="margin-top:8px;font-size:13px"></div>
    <div class="filter-row" style="margin-top:8px">
      <button class="btn sec" onclick="moverGal(-1)">◀ Anterior</button>
      <button class="btn sec" onclick="moverGal(1)">Siguiente ▶</button>
    </div>
  `;
  await cargarGaleria(true);
}
async function cargarGaleria(inicial=false){
  limpiarTimer();
  const sel = document.getElementById('gal-serv');
  const qs = sel && sel.value ? `?id_servicio=${encodeURIComponent(sel.value)}` : '';
  const d = await (await fetch(`/api/galeria${qs}`)).json();
  if (inicial && sel){
    sel.innerHTML = '<option value="">-- Ver Todos --</option>' + (d.servicios||[]).map(s =>
      `<option value="${s.id_servicio}">${esc(s.nom_servicio)} [${esc(s.estilo||'Estándar')}]</option>`
    ).join('');
  }
  st.galItems = d.items || [];
  st.galIdx = 0; st.viewIdx = 0; st.pausado = false;
  pintarGaleria();
}
function moverGal(delta){
  if (!st.galItems.length) return;
  st.galIdx = (st.galIdx + delta + st.galItems.length) % st.galItems.length;
  st.viewIdx = 0;
  pintarGaleria();
}
function pintarGaleria(){
  limpiarTimer();
  const visor = document.getElementById('gal-visor');
  if (!visor) return;
  if (!st.galItems.length){
    visor.innerHTML = '[ Sin registros en galería ]';
    document.getElementById('gal-info').textContent = '';
    return;
  }
  const it = st.galItems[st.galIdx];
  const vistas = [
    {src: it.frente, label: '1. FRENTE'},
    {src: it.lado,   label: '2. LADO / PERFIL'},
    {src: it.atras,  label: '3. ATRÁS / POSTERIOR'}
  ];
  const v = vistas[st.viewIdx % vistas.length];
  visor.innerHTML = v.src
    ? `<img class="gal-img" src="${v.src}" onclick="st.pausado=!st.pausado;pintarGaleria()" />`
    : `<div class="gal-box" onclick="st.pausado=!st.pausado;pintarGaleria()">[ Sin Toma ]</div>`;
  document.getElementById('gal-info').innerHTML =
    `<strong>${esc(it.nom_servicio)}</strong> · ${v.label} · ${st.pausado?'⏸ PAUSADO':'▶ REPRODUCIENDO'} (${st.galIdx+1}/${st.galItems.length})<br><span style="color:var(--fg-sec)">${esc(it.descripcion||'—')}</span>`;
  if (!st.pausado){
    st.timer = setTimeout(() => { st.viewIdx = (st.viewIdx + 1) % vistas.length; pintarGaleria(); }, 3000);
  }
}

/* Arranca en Opción 2 (Informe de Agenda) para ver el movimiento al entrar */
activarOpcion(2);
</script>
</body>
</html>
"""


@app.route("/")
def inicio():
    """
    - FUNCION: inicio
    - PROCESO: Lee index.html desde la misma carpeta del proyecto y lo envía.
    - RESULTADO: Muestra la ventana inicial del portal en el navegador.
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/menu")
def menu():
    """
    - FUNCION: menu
    - PROCESO: Renderiza el menú principal con las 3 opciones y foco en la 2.
    - RESULTADO: Devuelve el HTML interactivo conectado a las rutas /api/*.
    """
    return render_template_string(MENU_HTML)


@app.route("/api/salud")
def salud():
    """
    - FUNCION: salud
    - PROCESO: Verifica conectividad rápida con Neon PostgreSQL.
    - RESULTADO: Devuelve JSON con el estado de la base de datos.
    """
    try:
        conn = conectar_bd()
        conn.close()
        return jsonify({"ok": True, "motor_bd": "Neon PostgreSQL"})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    """
    - FUNCION: crear_cliente (Opción 1)
    - PROCESO: Valida datos del formulario e inserta un cliente en Neon.
    - RESULTADO: Devuelve JSON con el ID y datos del cliente creado.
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


@app.route("/api/agenda", methods=["GET"])
def obtener_agenda():
    """
    - FUNCION: obtener_agenda (Opción 2)
    - PROCESO: Consulta en Neon las citas reservadas de una fecha y su suma total.
    - RESULTADO: Devuelve JSON con `rows` y `total_suma`.
    """
    fecha = (request.args.get("fecha") or "").strip() or datetime.date.today().strftime("%Y-%m-%d")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT sa.id_ser_agen, sa.hora, s.nom_servicio,
                      e.nombres || ' ' || e.apellidos, c.nombre_apellido, sa.precio,
                      e.id_empleado, sa.atendido
               FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               JOIN servicio s ON sa.id_servicio = s.id_servicio
               JOIN empleado e ON sa.id_empleado = e.id_empleado
               JOIN cliente c ON a.id_cliente = c.id_cliente
               WHERE a.fecha_reserva = %s
               ORDER BY sa.hora ASC, e.nombres ASC, e.apellidos ASC""",
            (fecha,),
        )
        rows = [
            {
                "id_ser_agen": r[0], "hora": r[1], "nom_servicio": r[2],
                "empleado": r[3], "cliente": r[4], "precio": float(r[5] or 0.0),
                "id_empleado": r[6], "atendido": (r[7] or "NO").upper(),
            }
            for r in cur.fetchall()
        ]
        cur.execute(
            """SELECT SUM(sa.precio) FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE a.fecha_reserva = %s""",
            (fecha,),
        )
        total_suma = float(cur.fetchone()[0] or 0.0)
    finally:
        conn.close()
    return jsonify({"ok": True, "fecha": fecha, "rows": rows, "total_suma": total_suma})


@app.route("/api/catalogos-agenda", methods=["GET"])
def catalogos_agenda():
    """
    - FUNCION: catalogos_agenda (Opción 2)
    - PROCESO: Obtiene clientes, áreas operativas y empleados desde Neon.
    - RESULTADO: Devuelve JSON con las listas para el modal de agendar.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC")
        clientes = [{"id_cliente": r[0], "label": f"{r[1]} - {r[2]}"} for r in cur.fetchall()]
        cur.execute(
            """SELECT id_area, nom_area, nom_departamento FROM area
               WHERE UPPER(COALESCE(nom_area, '')) LIKE '%%OPERATIV%%'
                  OR UPPER(COALESCE(nom_departamento, '')) LIKE '%%SERVICI%%'
               ORDER BY nom_area ASC, nom_departamento ASC"""
        )
        areas = [{"id_area": r[0], "label": f"{r[1]} - {r[2] or 'General'}"} for r in cur.fetchall()]
        cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC")
        empleados = [{"id_empleado": r[0], "label": f"{r[1]} {r[2]}"} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "clientes": clientes, "areas": areas, "empleados": empleados})


@app.route("/api/servicios", methods=["GET"])
def listar_servicios():
    """
    - FUNCION: listar_servicios (Opción 2)
    - PROCESO: Filtra servicios por área o empleado (o lista todos).
    - RESULTADO: Devuelve JSON con los servicios y sus precios.
    """
    id_area = request.args.get("id_area")
    id_emp = request.args.get("id_empleado")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        if id_area:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC", (int(id_area),))
        elif id_emp:
            cur.execute(
                """SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio
                   FROM servicio s JOIN empleado_servicio es ON s.id_servicio = es.id_servicio
                   WHERE es.id_empleado = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
                   ORDER BY s.nom_servicio ASC""",
                (int(id_emp),),
            )
        else:
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [
            {"id_servicio": r[0], "precio": float(r[3] or 0.0), "label": f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}"}
            for r in cur.fetchall()
        ]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios})


@app.route("/api/empleados-servicio", methods=["GET"])
def empleados_por_servicio():
    """
    - FUNCION: empleados_por_servicio (Opción 2)
    - PROCESO: Busca empleados activos habilitados para un servicio.
    - RESULTADO: Devuelve JSON con la lista de empleados.
    """
    id_serv = request.args.get("id_servicio")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT e.id_empleado, e.nombres || ' ' || e.apellidos
               FROM empleado e JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
               WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
               ORDER BY e.nombres ASC""",
            (int(id_serv),),
        )
        empleados = [{"id_empleado": r[0], "label": r[1]} for r in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({"ok": True, "empleados": empleados})


@app.route("/api/agenda", methods=["POST"])
def crear_cita_agenda():
    """
    - FUNCION: crear_cita_agenda (Opción 2)
    - PROCESO: Valida límites (máx. 3 citas/día, sin choque horario), asigna
      empleado libre y crea/actualiza la agenda en Neon.
    - RESULTADO: Devuelve JSON confirmando la cita agendada.
    """
    payload = request.get_json(force=True) or {}
    id_cli = payload.get("id_cliente")
    fecha = (payload.get("fecha") or "").strip()
    hora = (payload.get("hora") or "").strip()
    id_serv = payload.get("id_servicio")
    if not id_cli or not fecha or not hora or not id_serv:
        return jsonify({"ok": False, "error": "Faltan datos"}), 400
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT COUNT(*) FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               WHERE a.id_cliente = %s AND a.fecha_reserva = %s""",
            (int(id_cli), fecha),
        )
        if cur.fetchone()[0] >= 3:
            return jsonify({"ok": False, "error": "Máximo 3 servicios/día"}), 400
        cur.execute(
            """SELECT COUNT(*) FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s""",
            (int(id_cli), fecha, hora),
        )
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente ya tiene cita a esa hora"}), 400
        cur.execute("SELECT precio FROM servicio WHERE id_servicio = %s", (int(id_serv),))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Servicio no encontrado"}), 404
        precio = float(row[0] or 0.0)
        cur.execute(
            """SELECT e.id_empleado FROM empleado e
               JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
               WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'""",
            (int(id_serv),),
        )
        emp_asignado = next((r[0] for r in cur.fetchall() if not _empleado_ocupado(cur, r[0], fecha, hora)), None)
        if emp_asignado is None:
            return jsonify({"ok": False, "error": "No hay empleado disponible"}), 409
        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("SELECT id_agenda FROM agenda WHERE id_cliente = %s AND fecha_reserva = %s ORDER BY id_agenda DESC LIMIT 1", (int(id_cli), fecha))
        ra = cur.fetchone()
        if ra:
            id_ag = ra[0]
            cur.execute("INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s,%s,%s,%s,%s,'NO')", (id_ag, int(id_serv), emp_asignado, hora, precio))
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_ag,))
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (float(cur.fetchone()[0] or 0.0), id_ag))
        else:
            cur.execute("INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina) VALUES (%s,%s,%s,%s,0) RETURNING id_agenda", (int(id_cli), fs, fecha, precio))
            id_ag = cur.fetchone()[0]
            cur.execute("INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s,%s,%s,%s,%s,'NO')", (id_ag, int(id_serv), emp_asignado, hora, precio))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": f"Cita agendada para las {hora}"})


@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
def toggle_atendida(id_ser_agen):
    """
    - FUNCION: toggle_atendida (Opción 2)
    - PROCESO: Alterna el estado `atendido` de una cita entre SI y NO.
    - RESULTADO: Devuelve JSON con el nuevo estado.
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
def obtener_cita(id_ser_agen):
    """
    - FUNCION: obtener_cita (Opción 2)
    - PROCESO: Consulta los detalles de una cita y el catálogo de servicios.
    - RESULTADO: Devuelve JSON con `cita` y `servicios`.
    """
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT sa.id_agenda, sa.id_servicio, sa.id_empleado, sa.hora, sa.precio,
                      a.fecha_reserva, c.nombre_apellido, c.nro_celular, sa.atendido
               FROM servicios_agendados sa
               JOIN agenda a ON sa.id_agenda = a.id_agenda
               JOIN cliente c ON a.id_cliente = c.id_cliente
               WHERE sa.id_ser_agen = %s""",
            (id_ser_agen,),
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": s[0], "precio": float(s[3] or 0.0), "label": f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}"} for s in cur.fetchall()]
    finally:
        conn.close()
    return jsonify({
        "ok": True,
        "cita": {
            "id_ser_agen": id_ser_agen, "id_agenda": row[0], "id_servicio": row[1],
            "id_empleado": row[2], "hora": row[3], "precio": float(row[4] or 0.0),
            "fecha_reserva": str(row[5]), "cliente": row[6], "celular": row[7],
            "atendido": (row[8] or "NO").upper(),
        },
        "servicios": servicios,
    })


@app.route("/api/citas/<int:id_ser_agen>", methods=["PUT"])
def actualizar_cita(id_ser_agen):
    """
    - FUNCION: actualizar_cita (Opción 2)
    - PROCESO: Valida disponibilidad y actualiza fecha, hora, servicio, empleado,
      precio, estado atendido y total de la agenda.
    - RESULTADO: Devuelve JSON confirmando la modificación.
    """
    p = request.get_json(force=True) or {}
    nf, nh = (p.get("fecha") or "").strip(), (p.get("hora") or "").strip()
    ns, ne = int(p.get("id_servicio")), int(p.get("id_empleado"))
    np_, na = float(p.get("precio", 0.0)), ("SI" if (p.get("atendido") or "NO").upper() == "SI" else "NO")
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT sa.id_agenda, a.id_cliente, a.propina FROM servicios_agendados sa JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s", (id_ser_agen,))
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada"}), 404
        id_agenda, id_cli, propina = base
        if _empleado_ocupado(cur, ne, nf, nh, excluir=id_ser_agen):
            return jsonify({"ok": False, "error": "Empleado ocupado"}), 409
        cur.execute("UPDATE servicios_agendados SET id_servicio=%s, id_empleado=%s, hora=%s, precio=%s, atendido=%s WHERE id_ser_agen=%s", (ns, ne, nh, np_, na, id_ser_agen))
        cur.execute("UPDATE agenda SET fecha_reserva=%s WHERE id_agenda=%s", (nf, id_agenda))
        cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda=%s", (id_agenda,))
        sub = float(cur.fetchone()[0] or 0.0)
        cur.execute("UPDATE agenda SET total=%s WHERE id_agenda=%s", (sub + float(propina or 0.0), id_agenda))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True, "message": "Cita modificada"})


@app.route("/api/citas/<int:id_ser_agen>", methods=["DELETE"])
def borrar_cita(id_ser_agen):
    """
    - FUNCION: borrar_cita (Opción 2)
    - PROCESO: Elimina una cita y recalcula o borra la cabecera de agenda si queda vacía.
    - RESULTADO: Devuelve JSON confirmando la eliminación.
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
def obtener_galeria():
    """
    - FUNCION: obtener_galeria (Opción 3)
    - PROCESO: Consulta servicios y fotos activas (frente, lado, atrás) en Neon.
    - RESULTADO: Devuelve JSON con `servicios` y `items` normalizados para el visor.
    """
    id_serv = (request.args.get("id_servicio") or "").strip()
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
        servicios = [{"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2]} for r in cur.fetchall()]
        if id_serv:
            cur.execute(
                """SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                   FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                   WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                   ORDER BY g.id_galeria DESC""",
                (int(id_serv),),
            )
        else:
            cur.execute(
                """SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                   FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                   WHERE UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                   ORDER BY s.nom_servicio, g.id_galeria DESC"""
            )
        items = [
            {
                "nom_servicio": r[0], "estilo": r[1],
                "frente": normalizar_imagen_src(r[2]), "lado": normalizar_imagen_src(r[3]),
                "atras": normalizar_imagen_src(r[4]), "descripcion": r[5], "fecha": str(r[6] or ""),
            }
            for r in cur.fetchall()
        ]
    finally:
        conn.close()
    return jsonify({"ok": True, "servicios": servicios, "items": items})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False, threaded=True)
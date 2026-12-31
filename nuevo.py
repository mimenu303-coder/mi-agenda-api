import datetime
import os
from flask import Flask, jsonify, render_template_string, request
import psycopg2

app = Flask(__name__)

# Lee la cadena de conexión desde Render (Variables de Entorno).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - FUNCION: normalizar_url_neon
    - PROCESO: Elimina parámetros que algunos drivers rechazan (channel_binding)
      y garantiza que exista sslmode=require para conectar por cifrado a Neon.
    - RESULTADO: Devuelve una URL de conexión limpia lista para psycopg2.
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
    - PROCESO: Verifica que exista DATABASE_URL y abre una conexión SSL
      hacia la base de datos PostgreSQL en Neon.
    - RESULTADO: Devuelve un objeto de conexión listo para ejecutar SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


def _empleado_ocupado(cur, id_emp: int, fecha: str, hora: str, excluir=None) -> bool:
    """
    - FUNCION: _empleado_ocupado
    - PROCESO: Consulta en servicios_agendados si el empleado ya tiene una cita
      en la misma fecha y hora (opcionalmente excluyendo una cita al editar).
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


MENU_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BAR SAP — Menú</title>
  <style>
    :root{--bg:#0e0b09;--card:#16120e;--card2:#241d16;--fg:#f8fafc;--mut:#c7b9a5;--acc:#f59e0b;--acc2:#d97706;--bri:#fde68a;--ok:#22c55e;--err:#dc2626;--bd:rgba(245,158,11,.35)}
    *{box-sizing:border-box}
    body{margin:0;padding:18px;background:var(--bg);color:var(--fg);font-family:system-ui,-apple-system,sans-serif}
    .caja{max-width:480px;margin:0 auto;background:var(--card);border:1px solid var(--acc);border-radius:16px;padding:18px}
    .top-hdr{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px}
    h2{margin:0;color:var(--bri);font-size:20px}
    .btn-reg-top{padding:8px 12px;border-radius:10px;border:none;background:var(--acc);color:#070605;font-weight:800;font-size:12px;cursor:pointer;white-space:nowrap}
    .tabs{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:14px}
    .tab{padding:10px 8px;border-radius:10px;border:1px solid var(--bd);background:var(--card2);color:var(--bri);font-weight:800;font-size:12px;cursor:pointer}
    .tab.active{background:var(--acc);color:#070605}
    .tab:disabled{opacity:.45;cursor:not-allowed}
    .panel{display:none}.panel.active{display:block}
    label{display:block;font-size:12px;color:var(--mut);margin-top:10px;font-weight:700}
    .lbl-row{display:flex;justify-content:space-between;align-items:center;margin-top:10px}
    .lbl-row label{margin-top:0}
    input,select{width:100%;padding:9px 10px;margin-top:4px;border-radius:9px;border:1px solid var(--bd);background:var(--card2);color:var(--fg)}
    .btn{width:100%;margin-top:12px;padding:11px;border-radius:10px;border:none;background:var(--acc);color:#070605;font-weight:800;cursor:pointer}
    .btn.sec{background:var(--acc2);color:#fff}.btn.dark{background:var(--card2);color:var(--bri);border:1px solid var(--bd)}.btn.red{background:var(--err);color:#fff}
    .bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:10px}
    .bar select,.bar input[type="date"]{width:auto;margin:0;flex:1;min-width:120px}
    .chip{padding:7px 10px;border-radius:9px;border:1px solid var(--bd);background:var(--card2);color:var(--bri);font-size:12px;font-weight:700;cursor:pointer}
    .chip.on{background:var(--acc);color:#070605}
    .lista{display:flex;flex-direction:column;gap:8px}
    .cita{background:#3b2808;color:var(--bri);border-radius:11px;padding:10px;display:flex;gap:10px;align-items:center;cursor:pointer}
    .cita.ok{background:#143622;color:#86efac}
    .chk{width:32px;height:32px;border-radius:8px;border:1px solid currentColor;background:rgba(0,0,0,.25);color:inherit;font-size:17px;cursor:pointer;flex-shrink:0}
    .libre{background:var(--card2);color:var(--mut);border:1px dashed var(--bd);border-radius:10px;padding:9px 12px;display:flex;justify-content:space-between;font-size:12px;cursor:pointer}
    .grp{background:#2a1f12;color:var(--bri);padding:7px 10px;border-radius:9px;font-size:12px;font-weight:800;margin-top:4px}
    .resumen{margin-top:12px;padding:10px 12px;border-radius:11px;background:var(--card2);border:1px solid var(--bd);font-size:13px;font-weight:700;color:var(--bri)}
    .modal{position:fixed;inset:0;background:rgba(0,0,0,.78);display:none;align-items:center;justify-content:center;padding:14px;z-index:50}
    .modal.open{display:flex}
    .mcard{width:100%;max-width:410px;background:var(--card);border:1px solid var(--acc);border-radius:15px;padding:16px}
    .row2{display:flex;gap:8px;margin-top:12px}.row2 .btn{margin-top:0}
    #msg,#msg-modal{margin-top:10px;font-size:13px;color:#86efac;white-space:pre-wrap}
    a{color:var(--bri);display:inline-block;margin-top:14px;font-size:13px}
  </style>
</head>
<body>
  <div class="caja">
    <div class="top-hdr">
      <h2>Menú BAR SAP</h2>
      <button class="btn-reg-top" type="button" onclick="abrirModalRegistro()">+ Registrar Cliente</button>
    </div>

    <div class="tabs">
      <button id="t1" class="tab" type="button" onclick="verTab('reg')">1. Registrarse</button>
      <button id="t2" class="tab active" type="button" onclick="verTab('agenda')">2. Informe Agenda</button>
      <button class="tab" type="button" disabled>3. Galería</button>
    </div>

    <div id="p-reg" class="panel">
      <form id="form-registro">
        <label>Celular * <input id="celular" required placeholder="0414-0000000" /></label>
        <label>Alias <input id="alias" placeholder="Opcional" /></label>
        <label>Nombre y Apellido * <input id="nombre" required placeholder="Ana Gómez" /></label>
        <label>Cumpleaños <input id="cumple" placeholder="15 de Mayo" /></label>
        <button class="btn" type="submit">Guardar en Neon</button>
      </form>
      <div id="msg"></div>
    </div>

    <div id="p-agenda" class="panel active">
      <div class="bar">
        <select id="inf-fecha" onchange="cargarAgenda()"></select>
        <button id="btn-orden" class="chip" type="button" onclick="toggleOrden()">HORA</button>
        <button id="btn-at" class="chip" type="button" onclick="toggleAtendidas()">TODAS</button>
        <button id="btn-pr" class="chip on" type="button" onclick="togglePrecios()">$</button>
      </div>
      <div id="agenda-lista" class="lista"></div>
      <div id="agenda-resumen" class="resumen">Cargando...</div>
    </div>

    <a href="/">← Volver a index.html</a>
  </div>

  <!-- Modal Registro Rápido (desde botón superior o desde Agendar) -->
  <div id="m-reg" class="modal" style="z-index:70" onclick="if(event.target===this)cerrar('m-reg')">
    <div class="mcard">
      <h3 style="margin:0 0 8px;color:var(--bri)">📝 Registro de Nuevo Cliente</h3>
      <form id="form-registro-modal">
        <label>Celular * <input id="m-celular" required placeholder="0414-0000000" /></label>
        <label>Alias <input id="m-alias" placeholder="Opcional" /></label>
        <label>Nombre y Apellido * <input id="m-nombre" required placeholder="Ana Gómez" /></label>
        <label>Cumpleaños <input id="m-cumple" placeholder="15 de Mayo" /></label>
        <div class="row2">
          <button class="btn" type="submit">Guardar Cliente</button>
          <button class="btn dark" type="button" onclick="cerrar('m-reg')">Cancelar</button>
        </div>
      </form>
      <div id="msg-modal"></div>
    </div>
  </div>

  <!-- Modal Agendar -->
  <div id="m-ag" class="modal" onclick="if(event.target===this)cerrar('m-ag')">
    <div class="mcard">
      <h3 id="ag-tit" style="margin:0 0 8px;color:var(--bri)">Agendar Cita</h3>
      <div class="lbl-row">
        <label>Cliente *</label>
        <button class="chip" type="button" onclick="abrirModalRegistro()">+ Nuevo cliente</button>
      </div>
      <select id="ag-cli"></select>
      <label>Área <select id="ag-area" onchange="cargarServArea()"></select></label>
      <label>Servicio * <select id="ag-serv"></select></label>
      <div class="row2">
        <button class="btn" type="button" onclick="guardarCita()">Confirmar</button>
        <button class="btn dark" type="button" onclick="cerrar('m-ag')">Cancelar</button>
      </div>
    </div>
  </div>

  <!-- Modal Editar/Eliminar -->
  <div id="m-ed" class="modal" onclick="if(event.target===this)cerrar('m-ed')">
    <div class="mcard">
      <h3 id="ed-cli" style="margin:0 0 8px;color:var(--bri)">Editar Cita</h3>
      <label>Fecha <input id="ed-fecha" type="date" /></label>
      <label>Hora <input id="ed-hora" /></label>
      <label>Servicio <select id="ed-serv" onchange="cargarEmpEd()"></select></label>
      <label>Empleado <select id="ed-emp"></select></label>
      <label>Precio ($) <input id="ed-precio" type="number" step="0.01" /></label>
      <label><input id="ed-at" type="checkbox" style="width:auto" /> Marcar como ATENDIDA</label>
      <div class="row2">
        <button class="btn" type="button" onclick="guardarEdicion()">Guardar</button>
        <button class="btn red" type="button" onclick="borrarCita()">Eliminar</button>
        <button class="btn dark" type="button" onclick="cerrar('m-ed')">Cerrar</button>
      </div>
    </div>
  </div>

  <script>
    const st = { orden: "HORA", soloAt: false, precios: true, agFecha: "", agHora: "", edId: null, servCache: [] };
    const cerrar = (id) => document.getElementById(id).classList.remove("open");
    const esc = (s) => String(s ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));

    function abrirModalRegistro() {
      document.getElementById("msg-modal").textContent = "";
      document.getElementById("form-registro-modal").reset();
      document.getElementById("m-reg").classList.add("open");
      setTimeout(() => document.getElementById("m-celular").focus(), 60);
    }

    function verTab(t) {
      document.getElementById("t1").classList.toggle("active", t === "reg");
      document.getElementById("t2").classList.toggle("active", t === "agenda");
      document.getElementById("p-reg").classList.toggle("active", t === "reg");
      document.getElementById("p-agenda").classList.toggle("active", t === "agenda");
      if (t === "agenda") cargarAgenda();
    }

    function initFechas() {
      const sel = document.getElementById("inf-fecha");
      const hoy = new Date();
      for (let i = 0; i < 5; i++) {
        const d = new Date(hoy); d.setDate(hoy.getDate() + i);
        const f = d.toISOString().slice(0, 10);
        sel.innerHTML += `<option value="${f}">${f}</option>`;
      }
    }

    function toggleOrden(){ st.orden = st.orden === "HORA" ? "EMPLEADO" : "HORA"; document.getElementById("btn-orden").textContent = st.orden; cargarAgenda(); }
    function toggleAtendidas(){ st.soloAt = !st.soloAt; const b = document.getElementById("btn-at"); b.textContent = st.soloAt ? "ATENDIDAS" : "TODAS"; b.classList.toggle("on", st.soloAt); cargarAgenda(); }
    function togglePrecios(){ st.precios = !st.precios; document.getElementById("btn-pr").classList.toggle("on", st.precios); cargarAgenda(); }

    async function cargarAgenda() {
      const fecha = document.getElementById("inf-fecha").value;
      const r = await fetch(`/api/agenda?fecha=${encodeURIComponent(fecha)}`);
      const d = await r.json();
      if (!d.ok) { document.getElementById("agenda-lista").textContent = d.error; return; }
      let rows = d.rows || [];
      if (st.soloAt) rows = rows.filter(x => x.atendido === "SI");
      const fp = (v) => st.precios ? `$${Number(v || 0).toFixed(2)}` : "******";
      let html = "";

      if (st.orden === "HORA") {
        const porHora = {};
        rows.forEach(x => (porHora[x.hora] = porHora[x.hora] || []).push(x));
        for (let h = 8; h <= 20; h++) {
          const hs = `${String(h).padStart(2, "0")}:00`;
          const cs = porHora[hs] || [];
          if (cs.length) {
            cs.forEach(c => {
              const ok = c.atendido === "SI";
              html += `<div class="cita ${ok ? "ok" : ""}" onclick="abrirEditar(${c.id_ser_agen})">
                <button class="chk" type="button" onclick="event.stopPropagation();toggleAt(${c.id_ser_agen})">${ok ? "☑" : "☐"}</button>
                <div style="flex:1"><strong>${esc(c.hora)} · ${esc(c.nom_servicio)}</strong><br><small>👤 ${esc(c.cliente)} · ✂ ${esc(c.empleado)}</small></div>
                <strong>${fp(c.precio)}</strong>
              </div>`;
            });
            html += `<div class="libre" onclick="abrirAgendar('${fecha}','${hs}')"><span>↳ [ AGENDAR OTRA ]</span><span>${fp(0)}</span></div>`;
          } else {
            html += `<div class="libre" onclick="abrirAgendar('${fecha}','${hs}')"><span><strong>${hs}</strong> · [ DISPONIBLE ]</span><span>${fp(0)}</span></div>`;
          }
        }
      } else {
        const porEmp = {};
        rows.forEach(x => (porEmp[x.empleado] = porEmp[x.empleado] || []).push(x));
        Object.keys(porEmp).sort().forEach(emp => {
          html += `<div class="grp">✂ ${esc(emp)} (${porEmp[emp].length})</div>`;
          porEmp[emp].forEach(c => {
            const ok = c.atendido === "SI";
            html += `<div class="cita ${ok ? "ok" : ""}" onclick="abrirEditar(${c.id_ser_agen})">
              <button class="chk" type="button" onclick="event.stopPropagation();toggleAt(${c.id_ser_agen})">${ok ? "☑" : "☐"}</button>
              <div style="flex:1"><strong>${esc(c.hora)} · ${esc(c.nom_servicio)}</strong><br><small>👤 ${esc(c.cliente)}</small></div>
              <strong>${fp(c.precio)}</strong>
            </div>`;
          });
        });
        if (!html) html = `<div class="libre"><span>Sin citas para este filtro</span><span>--</span></div>`;
      }

      document.getElementById("agenda-lista").innerHTML = html;
      const atRows = rows.filter(x => x.atendido === "SI");
      const ing = atRows.reduce((a, x) => a + Number(x.precio || 0), 0);
      document.getElementById("agenda-resumen").textContent = st.precios
        ? `Total día: $${Number(d.total_suma || 0).toFixed(2)} | Atendidas: ${atRows.length} | Ingresos: $${ing.toFixed(2)}`
        : `Total día: [OCULTO] | Atendidas: ${atRows.length} | Ingresos: [OCULTO]`;
    }

    async function toggleAt(id) {
      await fetch(`/api/citas/${id}/toggle-atendida`, { method: "POST" });
      cargarAgenda();
    }

    async function recargarClientesSelect(selId = null) {
      const d = await (await fetch("/api/catalogos-agenda")).json();
      const sel = document.getElementById("ag-cli");
      sel.innerHTML = (d.clientes || []).map(c => `<option value="${c.id_cliente}" ${selId && Number(c.id_cliente) === Number(selId) ? "selected" : ""}>${esc(c.label)}</option>`).join("");
      return d;
    }

    async function abrirAgendar(fecha, hora) {
      st.agFecha = fecha; st.agHora = hora;
      document.getElementById("ag-tit").textContent = `Agendar · ${fecha} ${hora}`;
      const d = await recargarClientesSelect();
      document.getElementById("ag-area").innerHTML = '<option value="">-- Área --</option>' + (d.areas || []).map(a => `<option value="${a.id_area}">${esc(a.label)}</option>`).join("");
      document.getElementById("ag-serv").innerHTML = "";
      document.getElementById("m-ag").classList.add("open");
    }

    async function cargarServArea() {
      const idArea = document.getElementById("ag-area").value;
      const d = await (await fetch(`/api/servicios?id_area=${encodeURIComponent(idArea)}`)).json();
      document.getElementById("ag-serv").innerHTML = (d.servicios || []).map(s => `<option value="${s.id_servicio}">${esc(s.label)}</option>`).join("");
    }

    async function guardarCita() {
      const body = {
        id_cliente: Number(document.getElementById("ag-cli").value),
        fecha: st.agFecha,
        hora: st.agHora,
        id_servicio: Number(document.getElementById("ag-serv").value),
      };
      const d = await (await fetch("/api/agenda", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body) })).json();
      if (!d.ok) { alert(d.error); return; }
      cerrar("m-ag"); cargarAgenda();
    }

    async function abrirEditar(id) {
      st.edId = id;
      const d = await (await fetch(`/api/citas/${id}`)).json();
      if (!d.ok) return;
      const c = d.cita;
      st.servCache = d.servicios || [];
      document.getElementById("ed-cli").textContent = `👤 ${c.cliente} (${c.celular})`;
      document.getElementById("ed-fecha").value = c.fecha_reserva;
      document.getElementById("ed-hora").value = c.hora;
      document.getElementById("ed-precio").value = Number(c.precio || 0).toFixed(2);
      document.getElementById("ed-at").checked = c.atendido === "SI";
      document.getElementById("ed-serv").innerHTML = st.servCache.map(s => `<option value="${s.id_servicio}" ${s.id_servicio===c.id_servicio?"selected":""}>${esc(s.label)}</option>`).join("");
      await cargarEmpEd(c.id_empleado);
      document.getElementById("m-ed").classList.add("open");
    }

    async function cargarEmpEd(selId = null) {
      const idServ = document.getElementById("ed-serv").value;
      const found = st.servCache.find(s => Number(s.id_servicio) === Number(idServ));
      if (found) document.getElementById("ed-precio").value = Number(found.precio || 0).toFixed(2);
      const d = await (await fetch(`/api/empleados-servicio?id_servicio=${encodeURIComponent(idServ)}`)).json();
      document.getElementById("ed-emp").innerHTML = (d.empleados || []).map(e => `<option value="${e.id_empleado}" ${e.id_empleado===selId?"selected":""}>${esc(e.label)}</option>`).join("");
    }

    async function guardarEdicion() {
      const body = {
        fecha: document.getElementById("ed-fecha").value,
        hora: document.getElementById("ed-hora").value,
        id_servicio: Number(document.getElementById("ed-serv").value),
        id_empleado: Number(document.getElementById("ed-emp").value),
        precio: Number(document.getElementById("ed-precio").value),
        atendido: document.getElementById("ed-at").checked ? "SI" : "NO",
      };
      const d = await (await fetch(`/api/citas/${st.edId}`, { method: "PUT", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body) })).json();
      if (!d.ok) { alert(d.error); return; }
      cerrar("m-ed"); cargarAgenda();
    }

    async function borrarCita() {
      if (!confirm("¿Eliminar esta cita?")) return;
      const d = await (await fetch(`/api/citas/${st.edId}`, { method: "DELETE" })).json();
      if (!d.ok) { alert(d.error); return; }
      cerrar("m-ed"); cargarAgenda();
    }

    async function enviarRegistro(payload, msgEl, formEl, esModal = false) {
      const d = await (await fetch("/api/clientes", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload) })).json();
      msgEl.textContent = d.ok ? `Cliente creado #${d.cliente.id}: ${d.cliente.nombre}` : `Error: ${d.error}`;
      if (d.ok) {
        formEl.reset();
        if (esModal) {
          if (document.getElementById("m-ag").classList.contains("open")) {
            await recargarClientesSelect(d.cliente.id);
          }
          setTimeout(() => cerrar("m-reg"), 700);
        }
      }
    }

    document.getElementById("form-registro").addEventListener("submit", async (e) => {
      e.preventDefault();
      await enviarRegistro(
        {
          celular: document.getElementById("celular").value.trim(),
          alias: document.getElementById("alias").value.trim(),
          nombre: document.getElementById("nombre").value.trim(),
          cumple: document.getElementById("cumple").value.trim(),
        },
        document.getElementById("msg"),
        e.target,
        false
      );
    });

    document.getElementById("form-registro-modal").addEventListener("submit", async (e) => {
      e.preventDefault();
      await enviarRegistro(
        {
          celular: document.getElementById("m-celular").value.trim(),
          alias: document.getElementById("m-alias").value.trim(),
          nombre: document.getElementById("m-nombre").value.trim(),
          cumple: document.getElementById("m-cumple").value.trim(),
        },
        document.getElementById("msg-modal"),
        e.target,
        true
      );
    });

    initFechas();
    cargarAgenda();
  </script>
</body>
</html>
"""


@app.route("/")
def inicio():
    """
    - FUNCION: inicio
    - PROCESO: Lee index.html desde la misma carpeta del script.
    - RESULTADO: Devuelve la ventana inicial del portal.
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/api/salud")
def salud():
    """
    - FUNCION: salud
    - PROCESO: Comprueba que psycopg2 pueda abrir y cerrar conexión con Neon.
    - RESULTADO: Responde JSON con ok=True si la BD está disponible.
    """
    try:
        conn = conectar_bd()
        conn.close()
        return jsonify({"ok": True, "motor_bd": "Neon PostgreSQL"})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/menu")
def menu():
    """
    - FUNCION: menu
    - PROCESO: Entrega la interfaz con Opción 1 (Registro) y Opción 2 (Informe de Agenda).
    - RESULTADO: Renderiza MENU_HTML en el navegador.
    """
    return render_template_string(MENU_HTML)


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    """
    - FUNCION: crear_cliente (Opción 1)
    - PROCESO: Valida celular/nombre e inserta el cliente en la tabla `cliente`.
    - RESULTADO: Devuelve JSON con el id y datos del cliente registrado.
    """
    payload = request.get_json(force=True) or {}
    celular = (payload.get("celular") or "").strip()
    alias = (payload.get("alias") or "").strip()
    nombre = (payload.get("nombre") or "").strip()
    cumple = (payload.get("cumple") or "").strip()
    if not celular or not nombre:
        return jsonify({"ok": False, "error": "Celular y nombre son obligatorios."}), 400
    nombre_final = f"{nombre} ({alias})" if alias else nombre
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO cliente (nro_celular, nombre_apellido, dia_cumpleanos) "
                "VALUES (%s, %s, %s) RETURNING id_cliente",
                (celular, nombre_final, cumple),
            )
            id_cliente = cur.fetchone()[0]
            conn.commit()
        finally:
            conn.close()
        return jsonify({"ok": True, "cliente": {"id": id_cliente, "celular": celular, "nombre": nombre_final}})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/agenda", methods=["GET"])
def obtener_agenda():
    """
    - FUNCION: obtener_agenda (Opción 2 - lectura)
    - PROCESO: Consulta citas del día en Neon uniendo agenda, servicios_agendados,
      servicio, empleado y cliente, y calcula la sumatoria del día.
    - RESULTADO: Devuelve JSON con `rows` y `total_suma`.
    """
    fecha = (request.args.get("fecha") or "").strip() or datetime.date.today().strftime("%Y-%m-%d")
    try:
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
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/catalogos-agenda", methods=["GET"])
def catalogos_agenda():
    """
    - FUNCION: catalogos_agenda
    - PROCESO: Obtiene clientes, áreas operativas/de servicio y empleados para el modal de agendar.
    - RESULTADO: Devuelve listas listas para rellenar los <select>.
    """
    try:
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
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/servicios", methods=["GET"])
def listar_servicios():
    """
    - FUNCION: listar_servicios
    - PROCESO: Filtra servicios por área (o empleado) en Neon.
    - RESULTADO: Devuelve JSON con los servicios y su precio formateado.
    """
    id_area = request.args.get("id_area")
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            if id_area:
                cur.execute(
                    "SELECT id_servicio, nom_servicio, estilo, precio FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC",
                    (int(id_area),),
                )
            else:
                cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
            servicios = [
                {
                    "id_servicio": r[0], "precio": float(r[3] or 0.0),
                    "label": f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}",
                }
                for r in cur.fetchall()
            ]
        finally:
            conn.close()
        return jsonify({"ok": True, "servicios": servicios})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/empleados-servicio", methods=["GET"])
def empleados_por_servicio():
    """
    - FUNCION: empleados_por_servicio
    - PROCESO: Busca empleados activos habilitados para un servicio dado.
    - RESULTADO: Devuelve JSON con la lista de empleados.
    """
    id_serv = request.args.get("id_servicio")
    try:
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
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/agenda", methods=["POST"])
def crear_cita_agenda():
    """
    - FUNCION: crear_cita_agenda
    - PROCESO: Valida tope de 3 servicios/día y choques, asigna empleado disponible
      e inserta el detalle en `servicios_agendados` (creando o actualizando `agenda`).
    - RESULTADO: Confirma la reserva con HTTP 200 o devuelve error de conflicto/validación.
    """
    payload = request.get_json(force=True) or {}
    id_cli = payload.get("id_cliente")
    fecha = (payload.get("fecha") or "").strip()
    hora = (payload.get("hora") or "").strip()
    id_serv = payload.get("id_servicio")
    if not id_cli or not fecha or not hora or not id_serv:
        return jsonify({"ok": False, "error": "Faltan datos."}), 400
    try:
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
                return jsonify({"ok": False, "error": "Máximo 3 servicios/día."}), 400
            cur.execute(
                """SELECT COUNT(*) FROM servicios_agendados sa
                   JOIN agenda a ON sa.id_agenda = a.id_agenda
                   WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s""",
                (int(id_cli), fecha, hora),
            )
            if cur.fetchone()[0] > 0:
                return jsonify({"ok": False, "error": "Cliente ya tiene cita a esa hora."}), 400
            cur.execute("SELECT precio FROM servicio WHERE id_servicio = %s", (int(id_serv),))
            r = cur.fetchone()
            if not r:
                return jsonify({"ok": False, "error": "Servicio no encontrado."}), 404
            precio = float(r[0] or 0.0)
            cur.execute(
                """SELECT e.id_empleado FROM empleado e
                   JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                   WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'""",
                (int(id_serv),),
            )
            emp_asignado = next((row[0] for row in cur.fetchall() if not _empleado_ocupado(cur, row[0], fecha, hora)), None)
            if emp_asignado is None:
                return jsonify({"ok": False, "error": "No hay empleado disponible."}), 409

            cur.execute(
                "SELECT id_agenda FROM agenda WHERE id_cliente = %s AND fecha_reserva = %s ORDER BY id_agenda DESC LIMIT 1",
                (int(id_cli), fecha),
            )
            ra = cur.fetchone()
            if ra:
                id_ag = ra[0]
                cur.execute(
                    "INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s,%s,%s,%s,%s,'NO')",
                    (id_ag, int(id_serv), emp_asignado, hora, precio),
                )
                cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_ag,))
                cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (float(cur.fetchone()[0] or 0.0), id_ag))
            else:
                fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    "INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina) VALUES (%s,%s,%s,%s,0) RETURNING id_agenda",
                    (int(id_cli), fs, fecha, precio),
                )
                id_ag = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO servicios_agendados (id_agenda, id_servicio, id_empleado, hora, precio, atendido) VALUES (%s,%s,%s,%s,%s,'NO')",
                    (id_ag, int(id_serv), emp_asignado, hora, precio),
                )
            conn.commit()
        finally:
            conn.close()
        return jsonify({"ok": True, "message": f"Cita agendada para las {hora}"})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
def toggle_atendida(id_ser_agen: int):
    """
    - FUNCION: toggle_atendida
    - PROCESO: Alterna el estado `atendido` entre 'SI' y 'NO' en `servicios_agendados`.
    - RESULTADO: Devuelve el nuevo estado en JSON.
    """
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute("SELECT atendido FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
            row = cur.fetchone()
            if not row:
                return jsonify({"ok": False, "error": "Cita no encontrada."}), 404
            nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
            cur.execute("UPDATE servicios_agendados SET atendido = %s WHERE id_ser_agen = %s", (nuevo, id_ser_agen))
            conn.commit()
        finally:
            conn.close()
        return jsonify({"ok": True, "atendido": nuevo})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/citas/<int:id_ser_agen>", methods=["GET"])
def obtener_cita(id_ser_agen: int):
    """
    - FUNCION: obtener_cita
    - PROCESO: Recupera los datos de una cita específica junto con el catálogo de servicios.
    - RESULTADO: Devuelve JSON con `cita` y `servicios` para rellenar el modal de edición.
    """
    try:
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
                return jsonify({"ok": False, "error": "Cita no encontrada."}), 404
            cur.execute("SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC")
            servicios = [
                {"id_servicio": s[0], "precio": float(s[3] or 0.0), "label": f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}"}
                for s in cur.fetchall()
            ]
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
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/citas/<int:id_ser_agen>", methods=["PUT"])
def actualizar_cita(id_ser_agen: int):
    """
    - FUNCION: actualizar_cita
    - PROCESO: Valida disponibilidad y duplicados, actualiza `servicios_agendados`
      y recalcula el total de `agenda` (subtotal + propina).
    - RESULTADO: Confirma la modificación o devuelve HTTP 409 si hay choque.
    """
    payload = request.get_json(force=True) or {}
    nf = (payload.get("fecha") or "").strip()
    nh = (payload.get("hora") or "").strip()
    ns = int(payload.get("id_servicio"))
    ne = int(payload.get("id_empleado"))
    np_ = float(payload.get("precio", 0.0))
    na = "SI" if (payload.get("atendido") or "NO").upper() == "SI" else "NO"
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute(
                """SELECT sa.id_agenda, a.id_cliente, a.propina FROM servicios_agendados sa
                   JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s""",
                (id_ser_agen,),
            )
            base = cur.fetchone()
            if not base:
                return jsonify({"ok": False, "error": "Cita no encontrada."}), 404
            id_agenda, id_cli, propina = base
            if _empleado_ocupado(cur, ne, nf, nh, excluir=id_ser_agen):
                return jsonify({"ok": False, "error": "Empleado ocupado."}), 409
            cur.execute(
                """UPDATE servicios_agendados
                   SET id_servicio=%s, id_empleado=%s, hora=%s, precio=%s, atendido=%s
                   WHERE id_ser_agen=%s""",
                (ns, ne, nh, np_, na, id_ser_agen),
            )
            cur.execute("UPDATE agenda SET fecha_reserva = %s WHERE id_agenda = %s", (nf, id_agenda))
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
            sub = float(cur.fetchone()[0] or 0.0)
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (sub + float(propina or 0.0), id_agenda))
            conn.commit()
        finally:
            conn.close()
        return jsonify({"ok": True, "message": "Cita modificada"})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/citas/<int:id_ser_agen>", methods=["DELETE"])
def borrar_cita(id_ser_agen: int):
    """
    - FUNCION: borrar_cita
    - PROCESO: Elimina el detalle en `servicios_agendados`; si no quedan citas en
      esa `agenda`, borra la cabecera, o si quedan, recalcula su total.
    - RESULTADO: Confirma la eliminación en JSON.
    """
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute(
                """SELECT sa.id_agenda, a.propina FROM servicios_agendados sa
                   JOIN agenda a ON sa.id_agenda = a.id_agenda WHERE sa.id_ser_agen = %s""",
                (id_ser_agen,),
            )
            base = cur.fetchone()
            if not base:
                return jsonify({"ok": False, "error": "Cita no encontrada."}), 404
            id_agenda, propina = base
            cur.execute("DELETE FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
            cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
            if cur.fetchone()[0] == 0:
                cur.execute("DELETE FROM agenda WHERE id_agenda = %s", (id_agenda,))
            else:
                cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
                st_val = float(cur.fetchone()[0] or 0.0)
                cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (st_val + float(propina or 0.0), id_agenda))
            conn.commit()
        finally:
            conn.close()
        return jsonify({"ok": True, "message": "Cita eliminada"})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)
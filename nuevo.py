import datetime
import os
from flask import Flask, jsonify, render_template_string, request
import psycopg2

app = Flask(__name__)

# Lee la cadena de conexión de Neon desde las variables de entorno de Render.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - FUNCION: normalizar_url_neon
    - PROCESO: Limpia parámetros como channel_binding que algunos drivers rechazan
      y garantiza que la URL de Neon incluya sslmode=require.
    - RESULTADO: Devuelve una cadena de conexión PostgreSQL lista para usar.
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
    - PROCESO: Verifica que exista DATABASE_URL y abre una conexión cifrada (SSL)
      hacia la base de datos Neon PostgreSQL.
    - RESULTADO: Devuelve un objeto de conexión activo para ejecutar SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


def normalizar_imagen_src(valor) -> str:
    """
    - FUNCION: normalizar_imagen_src
    - PROCESO: Revisa si el campo de imagen en la BD ya es una URL, un data URI
      base64 crudo o un nombre de archivo local.
    - RESULTADO: Devuelve una ruta o data URL válida para mostrar en <img>,
      o cadena vacía si no hay imagen.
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


MENU_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BAR SAP — Menú Principal</title>
  <style>
    :root {
      --bg-main: #070605;
      --bg-surface: #0E0B09;
      --bg-card: #16120E;
      --bg-card-alt: #1E1813;
      --bg-input: #241D16;
      --fg-primary: #F8FAFC;
      --fg-secondary: #C7B9A5;
      --fg-muted: #948777;
      --accent: #F59E0B;
      --accent-bright: #FDE68A;
      --accent2: #D97706;
      --success: #22C55E;
      --warn: #FBBF24;
      --border: rgba(245, 158, 11, 0.38);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 18px 12px 36px;
      background: radial-gradient(circle at top, #1b130b 0%, var(--bg-main) 65%);
      color: var(--fg-primary);
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      display: flex;
      justify-content: center;
    }
    .shell {
      width: 100%;
      max-width: 520px;
      background: rgba(14, 11, 9, 0.96);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 18px 45px rgba(0, 0, 0, 0.55);
    }
    .top-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-bottom: 14px;
    }
    .brand { font-size: 22px; font-weight: 900; color: var(--accent-bright); margin: 0; }
    .sub { font-size: 12px; color: var(--fg-secondary); margin: 2px 0 0; }
    .btn-link {
      background: var(--bg-input);
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 12px;
      text-decoration: none;
      font-size: 12px;
      font-weight: 700;
    }

    /* Menú destacado con tarjetas numeradas 1, 2, 3 */
    .menu-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin: 14px 0 18px;
    }
    .menu-card {
      background: var(--bg-card);
      border: 2px solid var(--border);
      border-radius: 14px;
      padding: 12px 10px;
      color: var(--fg-primary);
      cursor: pointer;
      text-align: left;
      transition: transform 0.1s ease, border-color 0.15s ease, background 0.15s ease;
    }
    .menu-card:hover { transform: translateY(-2px); border-color: var(--accent-bright); }
    .menu-num {
      display: inline-block;
      font-size: 11px;
      font-weight: 900;
      padding: 2px 8px;
      border-radius: 999px;
      margin-bottom: 6px;
      color: #070605;
    }
    .menu-card[data-op="1"] .menu-num { background: var(--accent); }
    .menu-card[data-op="2"] .menu-num { background: #38BDF8; }
    .menu-card[data-op="3"] .menu-num { background: #C084FC; }
    .menu-title { font-size: 13px; font-weight: 800; display: block; color: var(--accent-bright); }
    .menu-desc { font-size: 11px; color: var(--fg-secondary); display: block; margin-top: 3px; }
    .menu-card.active {
      background: var(--bg-card-alt);
      border-color: var(--accent-bright);
      box-shadow: 0 0 0 2px rgba(245, 158, 11, 0.25);
    }

    .panel {
      display: none;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px;
    }
    .panel.active { display: block; }
    .panel h3 { margin: 0 0 10px; color: var(--accent-bright); font-size: 17px; }

    label { display: block; font-size: 12px; font-weight: 700; color: var(--fg-secondary); margin: 10px 0 4px; }
    input, select {
      width: 100%;
      background: var(--bg-input);
      color: var(--fg-primary);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 9px 11px;
      font-size: 13px;
    }
    .btn-primary {
      width: 100%;
      margin-top: 14px;
      padding: 12px;
      border-radius: 12px;
      border: none;
      background: var(--accent);
      color: #070605;
      font-weight: 900;
      font-size: 14px;
      cursor: pointer;
    }
    .msg { margin-top: 10px; font-size: 13px; color: var(--success); white-space: pre-wrap; }
    .msg.err { color: #F87171; }

    /* Opción 2: Agenda */
    .filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
    .filters input[type="date"] { width: auto; flex: 1; min-width: 140px; }
    .chip {
      background: var(--bg-input);
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 8px 10px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .chip.active { background: var(--accent); color: #070605; }
    .cita-item {
      background: #3B2808;
      color: var(--accent-bright);
      border: 1px solid rgba(253, 230, 138, 0.25);
      border-radius: 12px;
      padding: 10px 12px;
      margin-bottom: 8px;
      display: flex;
      gap: 10px;
      align-items: center;
    }
    .cita-item.atendida { background: #143622; color: #86EFAC; border-color: rgba(134, 239, 172, 0.3); }
    .check-btn {
      width: 34px; height: 34px; border-radius: 8px; border: 1px solid currentColor;
      background: rgba(0,0,0,0.25); color: inherit; font-size: 18px; cursor: pointer; flex-shrink: 0;
    }
    .cita-info { flex: 1; min-width: 0; }
    .cita-top { font-size: 13px; font-weight: 800; display: flex; justify-content: space-between; gap: 8px; }
    .cita-sub { font-size: 11px; opacity: 0.92; margin-top: 3px; }
    .resumen {
      margin-top: 12px;
      padding: 12px;
      border-radius: 12px;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      font-size: 13px;
      font-weight: 800;
      color: var(--accent-bright);
    }

    /* Opción 3: Galería */
    .stage {
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      min-height: 250px;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      cursor: pointer;
    }
    .stage img { width: 100%; height: 280px; object-fit: cover; display: block; }
    .gal-tag { text-align: center; margin-top: 10px; font-size: 13px; font-weight: 800; color: var(--accent-bright); }
    .gal-status { text-align: center; font-size: 12px; color: var(--warn); margin-top: 3px; }
    .gal-meta { text-align: center; margin-top: 8px; font-size: 12px; color: var(--fg-secondary); white-space: pre-line; }
    .gal-nav { display: flex; justify-content: space-between; align-items: center; margin-top: 12px; }
  </style>
</head>
<body>
  <div class="shell">
    <div class="top-bar">
      <div>
        <h1 class="brand">✂ BAR SAP</h1>
        <p class="sub">Menú principal conectado a Neon PostgreSQL</p>
      </div>
      <a class="btn-link" href="/">← Inicio</a>
    </div>

    <div class="menu-grid" role="navigation" aria-label="Opciones del menú">
      <button id="tab-1" class="menu-card active" data-op="1" onclick="seleccionarOpcion(1)">
        <span class="menu-num">OPCIÓN 1</span>
        <span class="menu-title">Registrarse</span>
        <span class="menu-desc">Crear cliente en Neon</span>
      </button>
      <button id="tab-2" class="menu-card" data-op="2" onclick="seleccionarOpcion(2)">
        <span class="menu-num">OPCIÓN 2</span>
        <span class="menu-title">Informe Agenda</span>
        <span class="menu-desc">Ver y marcar citas</span>
      </button>
      <button id="tab-3" class="menu-card" data-op="3" onclick="seleccionarOpcion(3)">
        <span class="menu-num">OPCIÓN 3</span>
        <span class="menu-title">Galería / Revista</span>
        <span class="menu-desc">Carrusel 3 vistas</span>
      </button>
    </div>

    <!-- OPCIÓN 1: REGISTRARSE -->
    <section id="panel-1" class="panel active">
      <h3>1. Registro de Cliente</h3>
      <form id="form-registro">
        <label>Celular * <input id="reg-celular" required placeholder="0414-0000000" /></label>
        <label>Alias <input id="reg-alias" placeholder="Opcional" /></label>
        <label>Nombre y Apellido * <input id="reg-nombre" required placeholder="Ana Gómez" /></label>
        <label>Cumpleaños <input id="reg-cumple" placeholder="15 de Mayo" /></label>
        <button class="btn-primary" type="submit">Guardar Cliente en Neon</button>
      </form>
      <div id="reg-msg" class="msg"></div>
    </section>

    <!-- OPCIÓN 2: INFORME DE AGENDA -->
    <section id="panel-2" class="panel">
      <h3>2. Informe de Agenda</h3>
      <div class="filters">
        <input id="ag-fecha" type="date" onchange="cargarAgenda()" />
        <button id="btn-precios" class="chip active" type="button" onclick="togglePrecios()">💲 Precios</button>
        <button id="btn-atendidas" class="chip" type="button" onclick="toggleSoloAtendidas()">👁 Todas</button>
        <button class="chip" type="button" onclick="cargarAgenda()">🔄</button>
      </div>
      <div id="ag-lista"></div>
      <div id="ag-resumen" class="resumen">Selecciona una fecha para consultar.</div>
    </section>

    <!-- OPCIÓN 3: GALERÍA / REVISTA -->
    <section id="panel-3" class="panel">
      <h3>3. Galería / Revista</h3>
      <div class="filters">
        <select id="gal-servicio" onchange="cargarGaleria()">
          <option value="">-- Ver Todos los Servicios --</option>
        </select>
      </div>
      <div id="gal-stage" class="stage" onclick="togglePausaGaleria()">Cargando...</div>
      <div id="gal-tag" class="gal-tag"></div>
      <div id="gal-status" class="gal-status"></div>
      <div id="gal-meta" class="gal-meta"></div>
      <div class="gal-nav">
        <button class="chip" type="button" onclick="galAnterior()">◀ Anterior</button>
        <span id="gal-counter" style="font-size:13px;font-weight:800;">0/0</span>
        <button class="chip" type="button" onclick="galSiguiente()">Siguiente ▶</button>
      </div>
    </section>
  </div>

  <script>
    const estado = {
      verPrecios: true,
      soloAtendidas: false,
      filasAgenda: [],
      totalSuma: 0,
      itemsGal: [],
      galIdx: 0,
      vistaIdx: 0,
      pausada: false,
      timer: null,
    };

    function limpiarTimer() {
      if (estado.timer) { clearTimeout(estado.timer); estado.timer = null; }
    }

    function seleccionarOpcion(op) {
      limpiarTimer();
      [1, 2, 3].forEach((n) => {
        document.getElementById("tab-" + n).classList.toggle("active", n === op);
        document.getElementById("panel-" + n).classList.toggle("active", n === op);
      });
      if (op === 2) cargarAgenda();
      if (op === 3) cargarGaleria();
    }

    function esc(s) {
      return String(s ?? "").replace(/[&<>"']/g, (m) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[m]));
    }

    // --- Opción 1: Registro ---
    document.getElementById("form-registro").addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = document.getElementById("reg-msg");
      msg.classList.remove("err");
      msg.textContent = "Guardando...";
      const payload = {
        celular: document.getElementById("reg-celular").value.trim(),
        alias: document.getElementById("reg-alias").value.trim(),
        nombre: document.getElementById("reg-nombre").value.trim(),
        cumple: document.getElementById("reg-cumple").value.trim(),
      };
      try {
        const res = await fetch("/api/clientes", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "Error al registrar");
        msg.textContent = `Cliente guardado (#${data.cliente.id}): ${data.cliente.nombre}`;
        e.target.reset();
      } catch (err) {
        msg.classList.add("err");
        msg.textContent = "Error: " + err.message;
      }
    });

    // --- Opción 2: Informe de Agenda ---
    function togglePrecios() {
      estado.verPrecios = !estado.verPrecios;
      document.getElementById("btn-precios").classList.toggle("active", estado.verPrecios);
      renderAgenda();
    }

    function toggleSoloAtendidas() {
      estado.soloAtendidas = !estado.soloAtendidas;
      const btn = document.getElementById("btn-atendidas");
      btn.textContent = estado.soloAtendidas ? "👁 Atendidas" : "👁 Todas";
      btn.classList.toggle("active", estado.soloAtendidas);
      renderAgenda();
    }

    async function cargarAgenda() {
      const inputFecha = document.getElementById("ag-fecha");
      if (!inputFecha.value) {
        inputFecha.value = new Date().toISOString().slice(0, 10);
      }
      const lista = document.getElementById("ag-lista");
      lista.textContent = "Consultando agenda...";
      try {
        const res = await fetch(`/api/agenda?fecha=${encodeURIComponent(inputFecha.value)}`);
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "Error al consultar");
        estado.filasAgenda = data.rows || [];
        estado.totalSuma = Number(data.total_suma || 0);
        renderAgenda();
      } catch (err) {
        lista.innerHTML = `<div class="msg err">Error: ${esc(err.message)}</div>`;
      }
    }

    function renderAgenda() {
      const lista = document.getElementById("ag-lista");
      let rows = estado.filasAgenda;
      if (estado.soloAtendidas) {
        rows = rows.filter((r) => (r.atendido || "NO").toUpperCase() === "SI");
      }
      const fmt = (v) => estado.verPrecios ? `$${Number(v || 0).toFixed(2)}` : "******";

      if (!rows.length) {
        lista.innerHTML = `<div class="cita-sub">No hay citas para mostrar en esta fecha.</div>`;
      } else {
        lista.innerHTML = rows.map((r) => {
          const at = (r.atendido || "NO").toUpperCase() === "SI";
          return `
            <div class="cita-item ${at ? "atendida" : ""}">
              <button class="check-btn" type="button" onclick="toggleAtendida(${r.id_ser_agen})">${at ? "☑" : "☐"}</button>
              <div class="cita-info">
                <div class="cita-top">
                  <span>${esc(r.hora)} · ${esc(r.nom_servicio)}</span>
                  <span>${fmt(r.precio)}</span>
                </div>
                <div class="cita-sub">👤 ${esc(r.cliente)} · ✂ ${esc(r.empleado)}</div>
              </div>
            </div>`;
        }).join("");
      }

      const atendidas = rows.filter((r) => (r.atendido || "NO").toUpperCase() === "SI");
      const ingresos = atendidas.reduce((acc, r) => acc + Number(r.precio || 0), 0);
      document.getElementById("ag-resumen").textContent = estado.verPrecios
        ? `Total del día: $${estado.totalSuma.toFixed(2)} | Atendidas: ${atendidas.length} ($${ingresos.toFixed(2)})`
        : `Total del día: [OCULTO] | Atendidas: ${atendidas.length} ([OCULTO])`;
    }

    async function toggleAtendida(id) {
      try {
        const res = await fetch(`/api/citas/${id}/toggle-atendida`, { method: "POST" });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "No se pudo actualizar");
        await cargarAgenda();
      } catch (err) {
        alert("Error: " + err.message);
      }
    }

    // --- Opción 3: Galería / Revista ---
    async function cargarGaleria() {
      limpiarTimer();
      const sel = document.getElementById("gal-servicio");
      const idServ = sel.value;
      const qs = idServ ? `?id_servicio=${encodeURIComponent(idServ)}` : "";
      try {
        const res = await fetch(`/api/galeria${qs}`);
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "Error en galería");

        const actual = sel.value;
        sel.innerHTML = `<option value="">-- Ver Todos los Servicios --</option>` +
          (data.servicios || []).map((s) =>
            `<option value="${s.id_servicio}">${esc(s.nom_servicio)} [${esc(s.estilo || "Estándar")}]</option>`
          ).join("");
        sel.value = actual;

        estado.itemsGal = data.items || [];
        estado.galIdx = 0;
        estado.vistaIdx = 0;
        estado.pausada = false;
        renderGaleria();
      } catch (err) {
        document.getElementById("gal-stage").textContent = "Error: " + err.message;
      }
    }

    function renderGaleria() {
      limpiarTimer();
      const stage = document.getElementById("gal-stage");
      if (!estado.itemsGal.length) {
        stage.textContent = "[ Sin registros en la galería ]";
        document.getElementById("gal-tag").textContent = "";
        document.getElementById("gal-status").textContent = "";
        document.getElementById("gal-meta").textContent = "";
        document.getElementById("gal-counter").textContent = "0/0";
        return;
      }
      const item = estado.itemsGal[estado.galIdx];
      const vistas = [
        { src: item.frente, label: "1. FRENTE" },
        { src: item.lado, label: "2. LADO / PERFIL" },
        { src: item.atras, label: "3. ATRÁS / POSTERIOR" },
      ];
      const v = vistas[estado.vistaIdx % vistas.length];
      stage.innerHTML = v.src
        ? `<img src="${v.src}" alt="${esc(v.label)}" />`
        : `<div style="padding:20px;color:#c7b9a5;">[ Sin toma para esta vista ]</div>`;
      document.getElementById("gal-tag").textContent = `— ${v.label} —`;
      document.getElementById("gal-status").textContent = estado.pausada ? "⏸ PAUSADO (toca para reanudar)" : "▶ REPRODUCIENDO";
      document.getElementById("gal-meta").textContent =
        `${item.nom_servicio}\nEstilo: ${item.estilo || "—"} | Fecha: ${item.fecha || "—"}\n${item.descripcion || "—"}`;
      document.getElementById("gal-counter").textContent = `${estado.galIdx + 1}/${estado.itemsGal.length}`;

      if (!estado.pausada) {
        estado.timer = setTimeout(() => {
          estado.vistaIdx = (estado.vistaIdx + 1) % vistas.length;
          renderGaleria();
        }, 3000);
      }
    }

    function togglePausaGaleria() {
      if (!estado.itemsGal.length) return;
      estado.pausada = !estado.pausada;
      renderGaleria();
    }

    function galAnterior() {
      if (!estado.itemsGal.length) return;
      estado.galIdx = (estado.galIdx - 1 + estado.itemsGal.length) % estado.itemsGal.length;
      estado.vistaIdx = 0;
      renderGaleria();
    }

    function galSiguiente() {
      if (!estado.itemsGal.length) return;
      estado.galIdx = (estado.galIdx + 1) % estado.itemsGal.length;
      estado.vistaIdx = 0;
      renderGaleria();
    }
  </script>
</body>
</html>
"""


@app.route("/")
def inicio():
    """
    - FUNCION: inicio
    - PROCESO: Lee index.html desde la misma carpeta de nuevo.py y lo envía al navegador.
    - RESULTADO: Muestra la ventana de entrada del portal (HTTP 200).
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/api/salud")
def salud():
    """
    - FUNCION: salud
    - PROCESO: Abre y cierra una conexión rápida con Neon para confirmar disponibilidad.
    - RESULTADO: Devuelve JSON con ok=True si la base de datos respondió.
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
    - PROCESO: Entrega la interfaz con las 3 opciones destacadas (Registro, Agenda, Galería).
    - RESULTADO: Renderiza MENU_HTML en el navegador.
    """
    return render_template_string(MENU_HTML)


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    """
    - FUNCION: crear_cliente (Opción 1: Registrarse)
    - PROCESO: Valida celular y nombre, añade el alias si existe e inserta en `cliente`.
    - RESULTADO: Devuelve JSON con el ID y nombre del cliente creado.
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
    - FUNCION: obtener_agenda (Opción 2: Informe de Agenda)
    - PROCESO: Consulta en Neon las citas reservadas para la fecha solicitada y suma sus precios.
    - RESULTADO: Devuelve JSON con `rows` (citas) y `total_suma` (total del día).
    """
    fecha = (request.args.get("fecha") or "").strip() or datetime.date.today().strftime("%Y-%m-%d")
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT sa.id_ser_agen, sa.hora, s.nom_servicio,
                       e.nombres || ' ' || e.apellidos, c.nombre_apellido, sa.precio,
                       e.id_empleado, sa.atendido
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
            rows = [
                {
                    "id_ser_agen": r[0],
                    "hora": r[1],
                    "nom_servicio": r[2],
                    "empleado": r[3],
                    "cliente": r[4],
                    "precio": float(r[5] or 0.0),
                    "id_empleado": r[6],
                    "atendido": (r[7] or "NO").upper(),
                }
                for r in cur.fetchall()
            ]
            cur.execute(
                """
                SELECT SUM(sa.precio)
                FROM servicios_agendados sa
                JOIN agenda a ON sa.id_agenda = a.id_agenda
                WHERE a.fecha_reserva = %s
                """,
                (fecha,),
            )
            total_suma = float(cur.fetchone()[0] or 0.0)
        finally:
            conn.close()
        return jsonify({"ok": True, "fecha": fecha, "rows": rows, "total_suma": total_suma})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
def toggle_atendida(id_ser_agen):
    """
    - FUNCION: toggle_atendida (apoyo a Opción 2)
    - PROCESO: Alterna el estado `atendido` de una cita entre 'SI' y 'NO' en Neon.
    - RESULTADO: Devuelve JSON con el nuevo estado `atendido`.
    """
    try:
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
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/galeria", methods=["GET"])
def obtener_galeria():
    """
    - FUNCION: obtener_galeria (Opción 3: Galería / Revista)
    - PROCESO: Obtiene el catálogo de servicios y las fotos activas (frente, lado, atrás)
      filtrando opcionalmente por `id_servicio`.
    - RESULTADO: Devuelve JSON con `servicios` y `items` normalizados para el navegador.
    """
    id_serv = (request.args.get("id_servicio") or "").strip()
    try:
        conn = conectar_bd()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
            servicios = [{"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2]} for r in cur.fetchall()]

            if id_serv:
                cur.execute(
                    """
                    SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                    FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                    WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                    ORDER BY g.id_galeria DESC
                    """,
                    (int(id_serv),),
                )
            else:
                cur.execute(
                    """
                    SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado, g.doc_atras, g.descripcion, g.fecha
                    FROM galeria g JOIN servicio s ON g.id_servicio = s.id_servicio
                    WHERE UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                    ORDER BY s.nom_servicio, g.id_galeria DESC
                    """
                )
            items = [
                {
                    "nom_servicio": r[0],
                    "estilo": r[1],
                    "frente": normalizar_imagen_src(r[2]),
                    "lado": normalizar_imagen_src(r[3]),
                    "atras": normalizar_imagen_src(r[4]),
                    "descripcion": r[5],
                    "fecha": str(r[6] or ""),
                }
                for r in cur.fetchall()
            ]
        finally:
            conn.close()
        return jsonify({"ok": True, "servicios": servicios, "items": items})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)
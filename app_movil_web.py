"""
BAR SAP — App Web Móvil (Flask + Neon PostgreSQL)
Diseño móvil Dark-Amber Glass conectado a la base de datos Neon (spa-bar).
"""

import datetime
import os
from functools import wraps

import psycopg2
from flask import Flask, jsonify, render_template_string, request
from flask import send_from_directory


app = Flask(__name__)

RAW_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://neondb_owner:npg_5aHTnMtDIE9L@ep-dark-silence-b6qgi4e0-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
)


def normalizar_url_neon(url: str) -> str:
    limpia = (url or "").strip()
    for param in (
        "&channel_binding=require",
        "?channel_binding=require",
        "channel_binding=require",
    ):
        limpia = limpia.replace(param, "")
    if limpia and "sslmode=require" not in limpia:
        limpia += ("&" if "?" in limpia else "?") + "sslmode=require"
    return limpia


DATABASE_URL = normalizar_url_neon(RAW_DATABASE_URL)


def conectar_bd():
    return psycopg2.connect(DATABASE_URL, sslmode="require", connect_timeout=10)


def handle_db_errors(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except psycopg2.IntegrityError as exc:
            return jsonify({"ok": False, "error": f"Registro duplicado o conflicto de datos: {exc}"}), 409
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500

    return wrapper

@app.route("/")
def menu_alefdoor():
    return send_from_directory(".", "index.html")


@app.route("/bar-sap")
def bar_sap():
    return render_template_string(HTML_TEMPLATE)
  
def normalizar_imagen_src(valor):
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


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <meta name="theme-color" content="#070605" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  <title>BAR SAP — Móvil</title>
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
      --danger: #DC2626;
      --border: rgba(245, 158, 11, 0.35);
    }

    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }

    body {
      margin: 0;
      padding: 0;
      background: radial-gradient(circle at top, #1b130b 0%, var(--bg-main) 65%);
      color: var(--fg-primary);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      min-height: 100vh;
      display: flex;
      justify-content: center;
    }

    .app-shell {
      width: 100%;
      max-width: 460px;
      min-height: 100vh;
      background: rgba(7, 6, 5, 0.94);
      display: flex;
      flex-direction: column;
      border-left: 1px solid rgba(217, 119, 6, 0.16);
      border-right: 1px solid rgba(217, 119, 6, 0.16);
    }

    .top-status {
      background: var(--bg-surface);
      padding: 10px 14px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      border-bottom: 1px solid rgba(217, 119, 6, 0.22);
    }

    .status-badge {
      font-weight: 700;
      color: var(--fg-secondary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 72%;
    }

    .status-badge.active {
      color: var(--success);
    }

    .db-pill {
      background: var(--bg-card);
      color: var(--accent);
      border: 1px solid var(--border);
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 10px;
      font-weight: 800;
      letter-spacing: 0.5px;
    }

    .screen-header {
      background: linear-gradient(180deg, rgba(28, 22, 16, 0.98) 0%, var(--bg-card) 100%);
      padding: 12px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
      backdrop-filter: blur(10px);
    }

    .header-center {
      text-align: center;
      flex: 1;
    }

    .header-title {
      margin: 0;
      font-size: 17px;
      font-weight: 800;
      color: var(--accent-bright);
    }

    .header-sub {
      margin: 2px 0 0;
      font-size: 11px;
      color: var(--fg-secondary);
    }

    .btn-hdr {
      background: var(--bg-input);
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 7px 10px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }

    .btn-hdr.accent {
      background: var(--accent);
      color: #070605;
      border-color: var(--accent);
    }

    .main-content {
      flex: 1;
      padding: 16px 14px 24px;
    }

    .hero-card {
      background: linear-gradient(145deg, rgba(26, 20, 14, 0.96), rgba(14, 11, 9, 0.98));
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 22px 18px;
      text-align: center;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
      margin-bottom: 18px;
    }

    .hero-logo {
      font-size: 32px;
      font-weight: 900;
      color: var(--accent-bright);
      letter-spacing: 1px;
    }

    .hero-sub {
      margin-top: 6px;
      font-size: 12px;
      font-weight: 800;
      color: var(--accent);
      letter-spacing: 1.4px;
    }

    .hero-tagline {
      margin-top: 6px;
      font-size: 12px;
      font-style: italic;
      color: var(--fg-secondary);
    }

    .client-pill {
      margin-top: 14px;
      background: var(--bg-input);
      border: 1px solid rgba(245, 158, 11, 0.25);
      border-radius: 12px;
      padding: 9px 12px;
      font-size: 12px;
      font-weight: 700;
      color: var(--accent-bright);
    }

    .menu-stack {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .btn-main {
      width: 100%;
      padding: 15px 18px;
      border-radius: 14px;
      font-size: 15px;
      font-weight: 800;
      border: 1px solid var(--border);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: transform 0.08s ease, filter 0.15s ease;
    }

    .btn-main:active {
      transform: scale(0.985);
    }

    .btn-primary {
      background: var(--accent);
      color: #070605;
      border-color: var(--accent);
    }

    .btn-secondary {
      background: var(--accent2);
      color: #FFFFFF;
      border-color: var(--accent2);
    }

    .btn-dark {
      background: var(--bg-card);
      color: var(--accent-bright);
    }

    .filter-bar {
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 10px;
      margin-bottom: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .filter-row {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }

    select, input[type="text"], input[type="date"] {
      background: var(--bg-input);
      color: var(--fg-primary);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 10px;
      font-size: 13px;
      outline: none;
    }

    select:focus, input:focus {
      border-color: var(--accent-bright);
    }

    .chip-btn {
      background: var(--bg-card);
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 6px 9px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
    }

    .chip-btn.warn {
      color: var(--warn);
    }

    .chip-btn.active-toggle {
      background: var(--accent);
      color: #070605;
    }

    .check-inline {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 12px;
      color: var(--fg-secondary);
      font-weight: 700;
      cursor: pointer;
    }

    .agenda-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .emp-group-hdr {
      background: #2A1F12;
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 12px;
      font-size: 12px;
      font-weight: 800;
      margin-top: 4px;
    }

    .cita-card {
      background: #3B2808;
      color: #FDE68A;
      border: 1px solid rgba(253, 230, 138, 0.25);
      border-radius: 12px;
      padding: 10px 12px;
      display: flex;
      align-items: center;
      gap: 10px;
      cursor: pointer;
    }

    .cita-card.alt {
      background: #4D340B;
      color: #FEF3C7;
    }

    .cita-card.atendida {
      background: #143622;
      color: #86EFAC;
      border-color: rgba(134, 239, 172, 0.25);
    }

    .cita-card.atendida.alt {
      background: #1B462D;
      color: #BBF7D0;
    }

    .check-box-btn {
      width: 34px;
      height: 34px;
      border-radius: 9px;
      border: 1px solid currentColor;
      background: rgba(0, 0, 0, 0.25);
      color: inherit;
      font-size: 18px;
      font-weight: 900;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      cursor: pointer;
    }

    .cita-body {
      flex: 1;
      min-width: 0;
    }

    .cita-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      font-weight: 800;
      gap: 6px;
    }

    .cita-sub {
      font-size: 11px;
      opacity: 0.92;
      margin-top: 3px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .cita-price {
      font-size: 13px;
      font-weight: 900;
      text-align: right;
      flex-shrink: 0;
    }

    .slot-libre {
      background: var(--bg-card);
      color: var(--fg-secondary);
      border: 1px dashed rgba(245, 158, 11, 0.28);
      border-radius: 11px;
      padding: 9px 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      cursor: pointer;
    }

    .slot-libre.alt {
      background: var(--bg-card-alt);
    }

    .slot-libre.agendar-otra {
      background: #261D12;
      color: var(--accent);
      border-style: solid;
      font-style: italic;
      font-weight: 700;
    }

    .summary-box {
      margin-top: 14px;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 14px;
    }

    .summary-total {
      font-size: 14px;
      font-weight: 800;
      color: var(--accent-bright);
    }

    .summary-sub {
      margin-top: 4px;
      font-size: 12px;
      font-style: italic;
      color: var(--warn);
    }

    .gallery-stage {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 310px;
      max-height: 350px;
      cursor: pointer;
      position: relative;
    }

    .gallery-stage img {
      width: 100%;
      height: 320px;
      object-fit: cover;
      display: block;
    }

    .gallery-placeholder {
      padding: 28px 16px;
      text-align: center;
      color: var(--fg-secondary);
      font-size: 13px;
      font-weight: 700;
    }

    .gallery-tag {
      text-align: center;
      margin-top: 10px;
      font-size: 13px;
      font-weight: 800;
      color: var(--accent-bright);
    }

    .gallery-status {
      text-align: center;
      margin-top: 3px;
      font-size: 12px;
      font-style: italic;
      color: var(--accent);
    }

    .gallery-status.paused {
      color: var(--warn);
    }

    .gallery-meta {
      text-align: center;
      margin-top: 8px;
      padding: 0 8px;
    }

    .gallery-title {
      font-size: 14px;
      font-weight: 800;
      color: var(--fg-primary);
    }

    .gallery-desc {
      margin-top: 4px;
      font-size: 12px;
      color: var(--fg-secondary);
      line-height: 1.35;
    }

    .gallery-nav {
      margin-top: 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    .nav-arrow {
      background: var(--bg-card);
      color: var(--accent-bright);
      border: 1px solid var(--border);
      border-radius: 12px;
      width: 56px;
      height: 44px;
      font-size: 18px;
      font-weight: 900;
      cursor: pointer;
    }

    .nav-counter {
      font-size: 14px;
      font-weight: 800;
      color: var(--fg-secondary);
    }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.78);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 14px;
      z-index: 60;
      backdrop-filter: blur(4px);
    }

    #modal-agendar {
      z-index: 65;
    }

    #modal-modificar {
      z-index: 65;
    }

    #modal-registro {
      z-index: 80;
    }

    .modal-backdrop.open {
      display: flex;
    }

    .modal-card {
      width: 100%;
      max-width: 410px;
      max-height: 90vh;
      overflow-y: auto;
      background: var(--bg-card);
      border: 1px solid var(--accent);
      border-radius: 18px;
      padding: 18px 16px;
      box-shadow: 0 18px 45px rgba(0, 0, 0, 0.7);
    }

    .modal-title {
      margin: 0 0 4px;
      font-size: 17px;
      font-weight: 800;
      color: var(--accent-bright);
      text-align: center;
    }

    .modal-sub {
      margin: 0 0 14px;
      font-size: 11px;
      color: var(--fg-secondary);
      text-align: center;
    }

    .field-group {
      margin-bottom: 11px;
    }

    .field-label {
      display: block;
      font-size: 12px;
      font-weight: 700;
      color: var(--fg-secondary);
      margin-bottom: 4px;
    }

    .field-row-hdr {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 4px;
    }

    .w-full {
      width: 100%;
    }

    .tabs-bar {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
      margin-bottom: 10px;
    }

    .tab-btn {
      padding: 8px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg-input);
      color: var(--fg-secondary);
      font-size: 12px;
      font-weight: 800;
      cursor: pointer;
    }

    .tab-btn.active {
      background: var(--accent);
      color: #070605;
      border-color: var(--accent);
    }

    .modal-actions {
      display: flex;
      gap: 8px;
      margin-top: 14px;
      flex-wrap: wrap;
    }

    .btn-sm {
      flex: 1;
      padding: 10px 12px;
      border-radius: 11px;
      border: 1px solid var(--border);
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
    }

    .btn-danger {
      background: var(--danger);
      color: #FFFFFF;
      border-color: var(--danger);
    }

    .loading-overlay {
      position: fixed;
      inset: 0;
      background: rgba(7, 6, 5, 0.72);
      display: none;
      align-items: center;
      justify-content: center;
      z-index: 100;
      backdrop-filter: blur(2px);
    }

    .loading-overlay.open {
      display: flex;
    }

    .loading-box {
      background: var(--bg-card);
      border: 2px solid var(--accent2);
      border-radius: 16px;
      padding: 20px 24px;
      text-align: center;
      width: 270px;
    }

    .spinner {
      width: 40px;
      height: 40px;
      border: 4px solid rgba(245, 158, 11, 0.25);
      border-top-color: var(--accent);
      border-radius: 50%;
      margin: 0 auto 10px;
      animation: spin 0.8s linear infinite;
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }

    .toast {
      position: fixed;
      bottom: 18px;
      left: 50%;
      transform: translateX(-50%) translateY(80px);
      background: var(--bg-card-alt);
      color: var(--accent-bright);
      border: 1px solid var(--accent);
      padding: 10px 16px;
      border-radius: 12px;
      font-size: 12px;
      font-weight: 700;
      z-index: 120;
      opacity: 0;
      transition: all 0.25s ease;
      max-width: 90%;
      text-align: center;
    }

    .toast.show {
      opacity: 1;
      transform: translateX(-50%) translateY(0);
    }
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

  <!-- MODAL EMERGENTE: REGISTRARSE -->
  <div id="modal-registro" class="modal-backdrop" onclick="if(event.target===this) cerrarModal('modal-registro')">
    <div class="modal-card">
      <h3 class="modal-title">📝 Registro de Cliente</h3>
      <p class="modal-sub">Ventana emergente · Neon PostgreSQL</p>
      <div class="field-group">
        <label class="field-label">Número de celular *</label>
        <input id="reg-celular" type="text" class="w-full" placeholder="Ej: 0414-0000000" />
      </div>
      <div class="field-group">
        <label class="field-label">Alias (opcional)</label>
        <input id="reg-alias" type="text" class="w-full" placeholder="Ej: Pantera" />
      </div>
      <div class="field-group">
        <label class="field-label">Nombre y Apellido *</label>
        <input id="reg-nombre" type="text" class="w-full" placeholder="Ej: Carlos Pérez" />
      </div>
      <div class="field-group">
        <label class="field-label">Día de Cumpleaños (ej: 15 de Mayo)</label>
        <input id="reg-cumple" type="text" class="w-full" placeholder="15 de Mayo" />
      </div>
      <div class="modal-actions">
        <button class="btn-sm btn-primary" onclick="guardarRegistro()">✅ CREAR CUENTA</button>
        <button class="btn-sm btn-dark" onclick="cerrarModal('modal-registro')">Cancelar</button>
      </div>
    </div>
  </div>

  <!-- MODAL EMERGENTE: AGENDAR CITA -->
  <div id="modal-agendar" class="modal-backdrop" onclick="if(event.target===this) cerrarModal('modal-agendar')">
    <div class="modal-card">
      <h3 id="ag-titulo" class="modal-title">📅 Agendar Cita</h3>
      <p class="modal-sub">Selecciona cliente y servicio</p>

      <div class="field-group">
        <div class="field-row-hdr">
          <label class="field-label" style="margin:0;">Cliente *</label>
          <button class="chip-btn" type="button" onclick="abrirRegistroDesdeAgenda()">+ Nuevo cliente</button>
        </div>
        <select id="ag-cliente" class="w-full"></select>
      </div>

      <div class="tabs-bar">
        <button id="tab-area" class="tab-btn active" type="button" onclick="cambiarTabAgenda('AREA')">Por Área</button>
        <button id="tab-emp" class="tab-btn" type="button" onclick="cambiarTabAgenda('EMP')">Por Empleado</button>
      </div>

      <div id="panel-por-area">
        <div class="field-group">
          <label class="field-label">Área:</label>
          <select id="ag-area" class="w-full" onchange="cargarServiciosPorArea()"></select>
        </div>
        <div class="field-group">
          <label class="field-label">Servicio:</label>
          <select id="ag-serv-area" class="w-full"></select>
        </div>
      </div>

      <div id="panel-por-emp" style="display:none;">
        <div class="field-group">
          <label class="field-label">Empleado:</label>
          <select id="ag-emp" class="w-full" onchange="cargarServiciosPorEmpleado()"></select>
        </div>
        <div class="field-group">
          <label class="field-label">Servicio:</label>
          <select id="ag-serv-emp" class="w-full"></select>
        </div>
      </div>

      <div class="modal-actions">
        <button class="btn-sm btn-primary" onclick="confirmarAgendar()">✅ AGENDAR CITA</button>
        <button class="btn-sm btn-dark" onclick="cerrarModal('modal-agendar')">Cancelar</button>
      </div>
    </div>
  </div>

  <!-- MODAL EMERGENTE: MODIFICAR CITA -->
  <div id="modal-modificar" class="modal-backdrop" onclick="if(event.target===this) cerrarModal('modal-modificar')">
    <div class="modal-card">
      <h3 id="mod-cliente" class="modal-title">👤 Cliente</h3>
      <p id="mod-celular" class="modal-sub">📱 Celular</p>

      <div class="field-group">
        <label class="field-label">Fecha (AAAA-MM-DD):</label>
        <input id="mod-fecha" type="date" class="w-full" />
      </div>
      <div class="field-group">
        <label class="field-label">Hora (HH:MM):</label>
        <input id="mod-hora" type="text" class="w-full" />
      </div>
      <div class="field-group">
        <label class="field-label">Servicio:</label>
        <select id="mod-serv" class="w-full" onchange="onChangeModServicio()"></select>
      </div>
      <div class="field-group">
        <label class="field-label">Empleado:</label>
        <select id="mod-emp" class="w-full"></select>
      </div>
      <div class="field-group">
        <label class="field-label">Precio ($):</label>
        <input id="mod-precio" type="text" class="w-full" />
      </div>
      <div class="field-group">
        <label class="check-inline">
          <input id="mod-atendida" type="checkbox" />
          <span>☑ Marcar como ATENDIDA</span>
        </label>
      </div>

      <div class="modal-actions">
        <button class="btn-sm btn-primary" onclick="guardarModificacion()">💾 Guardar</button>
        <button class="btn-sm btn-danger" onclick="eliminarCita()">🗑 Eliminar</button>
        <button class="btn-sm btn-dark" onclick="cerrarModal('modal-modificar')">✖</button>
      </div>
    </div>
  </div>

  <!-- OVERLAY DE CARGA ("TRABAJANDO...") -->
  <div id="loading-overlay" class="loading-overlay">
    <div class="loading-box">
      <div class="spinner"></div>
      <div id="loading-msg" style="font-size:13px;font-weight:800;color:var(--accent-bright);">Trabajando...</div>
      <div style="font-size:11px;color:var(--fg-secondary);margin-top:4px;font-style:italic;">Por favor espera un momento...</div>
    </div>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    const state = {
      screen: 'inicio',
      clienteActual: null,
      ordenInforme: 'HORA',
      soloAtendidas: false,
      verPrecios: true,
      fechaInforme: '',
      galleryItems: [],
      galIdx: 0,
      viewIdx: 0,
      paused: false,
      timerCarrusel: null,
      agendarFecha: '',
      agendarHora: '',
      agendarModo: 'AREA',
      modCitaId: null,
      modServiciosCache: [],
      modEmpActual: null,
    };

    function setLoading(show, msg = 'Trabajando... procesando información') {
      const el = document.getElementById('loading-overlay');
      document.getElementById('loading-msg').textContent = msg;
      el.classList.toggle('open', !!show);
    }

    function showToast(msg) {
      const t = document.getElementById('toast');
      t.textContent = msg;
      t.classList.add('show');
      clearTimeout(t._hid);
      t._hid = setTimeout(() => t.classList.remove('show'), 2600);
    }

    async function api(url, opts = {}, loadingMsg = null) {
      if (loadingMsg) setLoading(true, loadingMsg);
      try {
        const res = await fetch(url, opts);
        const data = await res.json();
        if (!res.ok || data.ok === false) {
          throw new Error(data.error || 'Error en el servidor');
        }
        return data;
      } finally {
        if (loadingMsg) setLoading(false);
      }
    }

    function actualizarBarraCliente() {
      const badge = document.getElementById('top-client-status');
      if (state.clienteActual) {
        badge.textContent = `● Cliente: ${state.clienteActual.nombre}`;
        badge.classList.add('active');
      } else {
        badge.textContent = '● Invitado · Sin sesión activa';
        badge.classList.remove('active');
      }
    }

    function limpiarTemporizadores() {
      if (state.timerCarrusel) {
        clearTimeout(state.timerCarrusel);
        state.timerCarrusel = null;
      }
    }

    function abrirModal(id) {
      document.getElementById(id).classList.add('open');
    }

    function cerrarModal(id) {
      document.getElementById(id).classList.remove('open');
    }

    // ---------------- INICIO ----------------
    function mostrarInicio() {
      limpiarTemporizadores();
      state.screen = 'inicio';
      actualizarBarraCliente();

      const clienteBox = state.clienteActual
        ? `<div class="client-pill">👤 ${esc(state.clienteActual.nombre)} · 📱 ${esc(state.clienteActual.celular)}</div>`
        : '';

      document.getElementById('view-container').innerHTML = `
        <div class="hero-card">
          <div class="hero-logo">✂ BAR SAP</div>
          <div class="hero-sub">BARBERÍA · SPA · PELUQUERÍA</div>
          <div class="hero-tagline">Estilo Dark-Amber Glass · Agenda & Revista</div>
          ${clienteBox}
        </div>
        <div class="menu-stack">
          <button class="btn-main btn-primary" onclick="abrirRegistro()">📝 REGISTRARSE</button>
          <button class="btn-main btn-secondary" onclick="mostrarInformeAgenda()">📋 INFORME DE AGENDA</button>
          <button class="btn-main btn-dark" onclick="mostrarGaleria()">🖼 GALERÍA / REVISTA</button>
        </div>
      `;
    }

    // ---------------- REGISTRO EMERGENTE ----------------
    function abrirRegistro() {
      ['reg-celular', 'reg-alias', 'reg-nombre', 'reg-cumple'].forEach(id => {
        document.getElementById(id).value = '';
      });
      const regEl = document.getElementById('modal-registro');
      // Mover al final del body para garantizar prioridad de apilamiento encima de otros modales
      if (regEl && regEl.parentElement === document.body) {
        document.body.appendChild(regEl);
      }
      abrirModal('modal-registro');
      setTimeout(() => document.getElementById('reg-celular').focus(), 80);
    }

    async function guardarRegistro() {
      const celular = document.getElementById('reg-celular').value.trim();
      const alias = document.getElementById('reg-alias').value.trim();
      const nombre = document.getElementById('reg-nombre').value.trim();
      const cumple = document.getElementById('reg-cumple').value.trim();

      if (!celular) {
        showToast('Debes ingresar tu número de celular.');
        return;
      }
      if (!nombre) {
        showToast('Debes ingresar tu nombre y apellido.');
        return;
      }

      try {
        const data = await api('/api/clientes', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ celular, alias, nombre, cumple }),
        }, 'Trabajando... guardando tu registro');

        state.clienteActual = data.cliente;
        cerrarModal('modal-registro');
        actualizarBarraCliente();
        showToast(`¡Bienvenido, ${data.cliente.nombre}!`);

        if (state.screen === 'inicio') {
          mostrarInicio();
        }
        if (document.getElementById('modal-agendar').classList.contains('open')) {
          await poblarSelectClientesAgendar(data.cliente.id);
        }
      } catch (err) {
        showToast(err.message);
      }
    }

    // ---------------- GALERÍA / REVISTA ----------------
    async function mostrarGaleria() {
      limpiarTemporizadores();
      state.screen = 'galeria';
      state.paused = false;

      document.getElementById('view-container').innerHTML = `
        <div class="screen-header">
          <button class="btn-hdr" onclick="mostrarInicio()">← Volver</button>
          <div class="header-center">
            <h2 class="header-title">🖼 Galería / Revista</h2>
            <p class="header-sub">Toca la imagen para pausar o reanudar</p>
          </div>
          <div style="width:62px;"></div>
        </div>

        <div class="filter-bar" style="margin-top:12px;">
          <div class="filter-row">
            <label style="font-size:12px;font-weight:700;color:var(--fg-secondary);">Servicio:</label>
            <select id="gal-servicio" style="flex:1;"></select>
            <button class="chip-btn active-toggle" onclick="buscarGaleria()">🔍 Buscar</button>
          </div>
        </div>

        <div id="gal-stage" class="gallery-stage" onclick="togglePausaGaleria()">
          <div class="gallery-placeholder">Trabajando... cargando galería</div>
        </div>
        <div id="gal-tag" class="gallery-tag"></div>
        <div id="gal-status" class="gallery-status"></div>
        <div class="gallery-meta">
          <div id="gal-titulo" class="gallery-title"></div>
          <div id="gal-desc" class="gallery-desc"></div>
        </div>
        <div class="gallery-nav">
          <button class="nav-arrow" onclick="galAnterior()">◀</button>
          <div id="gal-counter" class="nav-counter">0/0</div>
          <button class="nav-arrow" onclick="galSiguiente()">▶</button>
        </div>
      `;

      try {
        const data = await api('/api/galeria', {}, 'Trabajando... cargando galería y servicios');
        const sel = document.getElementById('gal-servicio');
        sel.innerHTML = '<option value="">-- Ver Todos --</option>';
        (data.servicios || []).forEach(s => {
          const opt = document.createElement('option');
          opt.value = s.id_servicio;
          opt.textContent = `${s.nom_servicio} [${s.estilo || 'Estándar'}]`;
          sel.appendChild(opt);
        });
        cargarItemsGaleria(data.items || []);
      } catch (err) {
        showToast(err.message);
      }
    }

    async function buscarGaleria() {
      const idServ = document.getElementById('gal-servicio').value;
      const qs = idServ ? `?id_servicio=${encodeURIComponent(idServ)}` : '';
      try {
        const data = await api(`/api/galeria${qs}`, {}, 'Trabajando... consultando galería');
        state.paused = false;
        cargarItemsGaleria(data.items || []);
      } catch (err) {
        showToast(err.message);
      }
    }

    function cargarItemsGaleria(items) {
      limpiarTemporizadores();
      state.galleryItems = items;
      state.galIdx = 0;
      state.viewIdx = 0;
      renderGaleriaActual();
    }

    function vistasDelItem(item) {
      return [
        { src: item.frente, label: '1. FRENTE' },
        { src: item.lado, label: '2. LADO / PERFIL' },
        { src: item.atras, label: '3. ATRÁS / POSTERIOR' },
      ];
    }

    function renderGaleriaActual() {
      limpiarTemporizadores();
      const stage = document.getElementById('gal-stage');
      if (!stage) return;

      if (!state.galleryItems.length) {
        stage.innerHTML = '<div class="gallery-placeholder">[ Sin registros disponibles ]</div>';
        document.getElementById('gal-tag').textContent = '';
        document.getElementById('gal-status').textContent = '';
        document.getElementById('gal-titulo').textContent = '';
        document.getElementById('gal-desc').textContent = '';
        document.getElementById('gal-counter').textContent = '0/0';
        return;
      }

      const item = state.galleryItems[state.galIdx];
      const vistas = vistasDelItem(item);
      const vista = vistas[state.viewIdx % vistas.length];

      document.getElementById('gal-titulo').textContent = item.nom_servicio;
      document.getElementById('gal-desc').textContent =
        `Estilo: ${item.estilo || '—'}   |   Fecha: ${item.fecha || '—'}\n${item.descripcion || '—'}`;
      document.getElementById('gal-counter').textContent = `${state.galIdx + 1}/${state.galleryItems.length}`;
      document.getElementById('gal-tag').textContent = `— ${vista.label} —`;

      const statusEl = document.getElementById('gal-status');
      if (state.paused) {
        statusEl.textContent = '⏸ PAUSADO — toca la foto para reanudar';
        statusEl.classList.add('paused');
      } else {
        statusEl.textContent = '▶ REPRODUCIENDO — toca la foto para pausar';
        statusEl.classList.remove('paused');
      }

      if (vista.src) {
        stage.innerHTML = `<img src="${vista.src}" alt="${esc(vista.label)}" onerror="this.outerHTML='<div class=\\'gallery-placeholder\\'>[ Sin Toma ]</div>'" />`;
      } else {
        stage.innerHTML = '<div class="gallery-placeholder">[ Sin Toma ]</div>';
      }

      if (!state.paused) {
        state.timerCarrusel = setTimeout(() => {
          state.viewIdx = (state.viewIdx + 1) % vistas.length;
          renderGaleriaActual();
        }, 3000);
      }
    }

    function togglePausaGaleria() {
      if (!state.galleryItems.length) return;
      state.paused = !state.paused;
      renderGaleriaActual();
    }

    function galAnterior() {
      if (!state.galleryItems.length) return;
      state.galIdx = (state.galIdx - 1 + state.galleryItems.length) % state.galleryItems.length;
      state.viewIdx = 0;
      renderGaleriaActual();
    }

    function galSiguiente() {
      if (!state.galleryItems.length) return;
      state.galIdx = (state.galIdx + 1) % state.galleryItems.length;
      state.viewIdx = 0;
      renderGaleriaActual();
    }

    // ---------------- INFORME DE AGENDA ----------------
    function fechasProximosDias(n = 5) {
      const arr = [];
      const base = new Date();
      for (let i = 0; i < n; i++) {
        const d = new Date(base);
        d.setDate(base.getDate() + i);
        arr.push(d.toISOString().slice(0, 10));
      }
      return arr;
    }

    async function mostrarInformeAgenda() {
      limpiarTemporizadores();
      state.screen = 'agenda';
      const dias = fechasProximosDias(5);
      if (!state.fechaInforme || !dias.includes(state.fechaInforme)) {
        state.fechaInforme = dias[0];
      }

      document.getElementById('view-container').innerHTML = `
        <div class="screen-header">
          <button class="btn-hdr" onclick="mostrarInicio()">← Volver</button>
          <div class="header-center">
            <h2 class="header-title">📋 Informe de Agenda</h2>
            <p class="header-sub">Toca ☑/☐ atendida · Toca cita o slot para editar/agendar</p>
          </div>
          <button class="btn-hdr accent" onclick="abrirRegistro()">📝 Registrar</button>
        </div>

        <div class="filter-bar" style="margin-top:12px;">
          <div class="filter-row">
            <label style="font-size:12px;font-weight:700;color:var(--fg-secondary);">Fecha:</label>
            <select id="inf-fecha" onchange="onChangeFechaInforme()">
              ${dias.map(d => `<option value="${d}" ${d === state.fechaInforme ? 'selected' : ''}>${d}</option>`).join('')}
            </select>
            <label class="check-inline">
              <input id="inf-precios" type="checkbox" ${state.verPrecios ? 'checked' : ''} onchange="onTogglePrecios()" />
              <span>Precios</span>
            </label>
            <button class="chip-btn active-toggle" onclick="cargarInformeAgenda()">🔄</button>
          </div>
          <div class="filter-row">
            <button id="btn-orden-inf" class="chip-btn" onclick="toggleOrdenInforme()">🔀 ${state.ordenInforme}</button>
            <button id="btn-atend-inf" class="chip-btn warn ${state.soloAtendidas ? 'active-toggle' : ''}" onclick="toggleSoloAtendidas()">
              👁 ${state.soloAtendidas ? 'ATENDIDAS' : 'TODAS'}
            </button>
          </div>
        </div>

        <div id="agenda-lista" class="agenda-list"></div>

        <div class="summary-box">
          <div id="inf-total" class="summary-total">Trabajando... calculando totales</div>
          <div id="inf-atendidas-resumen" class="summary-sub"></div>
        </div>
      `;

      await cargarInformeAgenda();
    }

    function onChangeFechaInforme() {
      state.fechaInforme = document.getElementById('inf-fecha').value;
      cargarInformeAgenda();
    }

    function onTogglePrecios() {
      state.verPrecios = document.getElementById('inf-precios').checked;
      cargarInformeAgenda();
    }

    function toggleOrdenInforme() {
      state.ordenInforme = state.ordenInforme === 'HORA' ? 'EMPLEADO' : 'HORA';
      document.getElementById('btn-orden-inf').textContent = `🔀 ${state.ordenInforme}`;
      cargarInformeAgenda();
    }

    function toggleSoloAtendidas() {
      state.soloAtendidas = !state.soloAtendidas;
      const btn = document.getElementById('btn-atend-inf');
      btn.textContent = `👁 ${state.soloAtendidas ? 'ATENDIDAS' : 'TODAS'}`;
      btn.classList.toggle('active-toggle', state.soloAtendidas);
      cargarInformeAgenda();
    }

    async function cargarInformeAgenda() {
      const fecha = state.fechaInforme;
      if (!fecha) return;
      try {
        const data = await api(
          `/api/agenda?fecha=${encodeURIComponent(fecha)}`,
          {},
          `Trabajando... cargando agenda (${fecha})`
        );
        renderInformeAgenda(data);
      } catch (err) {
        showToast(err.message);
      }
    }

    function renderInformeAgenda(data) {
      const cont = document.getElementById('agenda-lista');
      if (!cont) return;

      let rows = data.rows || [];
      if (state.soloAtendidas) {
        rows = rows.filter(r => (r.atendido || 'NO').toUpperCase() === 'SI');
      }

      const fmtPrecio = val => state.verPrecios ? `$${Number(val || 0).toFixed(2)}` : '******';
      let html = '';

      if (state.ordenInforme === 'HORA') {
        const porHora = {};
        rows.forEach(r => {
          porHora[r.hora] = porHora[r.hora] || [];
          porHora[r.hora].push(r);
        });

        let rc = 0;
        let lc = 0;
        for (let h = 8; h <= 20; h++) {
          const horaStr = `${String(h).padStart(2, '0')}:00`;
          const citas = porHora[horaStr] || [];
          if (citas.length) {
            citas.forEach((r, idx) => {
              const atend = (r.atendido || 'NO').toUpperCase() === 'SI';
              const altClass = rc % 2 === 1 ? 'alt' : '';
              const atendClass = atend ? 'atendida' : '';
              rc++;
              html += `
                <div class="cita-card ${altClass} ${atendClass}" onclick="abrirModificarCita(${r.id_ser_agen})">
                  <button class="check-box-btn" type="button" onclick="event.stopPropagation(); toggleAtendida(${r.id_ser_agen})">${atend ? '☑' : '☐'}</button>
                  <div class="cita-body">
                    <div class="cita-top">
                      <span>${idx === 0 ? horaStr : '↳'} · RESERVADO</span>
                      <span>${esc(r.nom_servicio)}</span>
                    </div>
                    <div class="cita-sub">👤 ${esc(r.cliente)} · ✂ ${esc(r.empleado)}</div>
                  </div>
                  <div class="cita-price">${fmtPrecio(r.precio)}</div>
                </div>
              `;
            });
            html += `
              <div class="slot-libre agendar-otra" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}', '${horaStr}')">
                <span>↳ [ AGENDAR OTRA ]</span>
                <span>${fmtPrecio(0)}</span>
              </div>
            `;
          } else {
            const altClass = lc % 2 === 1 ? 'alt' : '';
            lc++;
            html += `
              <div class="slot-libre ${altClass}" onclick="abrirAgendarSlot('${esc(state.fechaInforme)}', '${horaStr}')">
                <span><strong>${horaStr}</strong> · [ DISPONIBLE ]</span>
                <span>${fmtPrecio(0)}</span>
              </div>
            `;
          }
        }
      } else {
        if (!rows.length) {
          html = '<div class="slot-libre"><span>SIN CITAS PARA ESTA FECHA</span><span>--</span></div>';
        } else {
          const porEmp = {};
          rows.forEach(r => {
            porEmp[r.empleado] = porEmp[r.empleado] || [];
            porEmp[r.empleado].push(r);
          });
          Object.keys(porEmp).sort().forEach(emp => {
            const citas = porEmp[emp].sort((a, b) => a.hora.localeCompare(b.hora));
            const atenCount = citas.filter(c => (c.atendido || 'NO').toUpperCase() === 'SI').length;
            html += `<div class="emp-group-hdr">👤 ${esc(emp)} · ${citas.length} cita(s) · ${atenCount} atendida(s)</div>`;
            citas.forEach((r, idx) => {
              const atend = (r.atendido || 'NO').toUpperCase() === 'SI';
              const altClass = idx % 2 === 1 ? 'alt' : '';
              const atendClass = atend ? 'atendida' : '';
              html += `
                <div class="cita-card ${altClass} ${atendClass}" onclick="abrirModificarCita(${r.id_ser_agen})">
                  <button class="check-box-btn" type="button" onclick="event.stopPropagation(); toggleAtendida(${r.id_ser_agen})">${atend ? '☑' : '☐'}</button>
                  <div class="cita-body">
                    <div class="cita-top">
                      <span>${esc(r.hora)} · RESERVADO</span>
                      <span>${esc(r.nom_servicio)}</span>
                    </div>
                    <div class="cita-sub">👤 ${esc(r.cliente)}</div>
                  </div>
                  <div class="cita-price">${fmtPrecio(r.precio)}</div>
                </div>
              `;
            });
          });
        }
      }

      cont.innerHTML = html;

      const atendidasRows = rows.filter(r => (r.atendido || 'NO').toUpperCase() === 'SI');
      const sumaAtendidas = atendidasRows.reduce((acc, r) => acc + Number(r.precio || 0), 0);

      if (state.verPrecios) {
        document.getElementById('inf-total').textContent =
          `Sumatoria Total de Precios: $${Number(data.total_suma || 0).toFixed(2)}`;
        document.getElementById('inf-atendidas-resumen').textContent =
          `Resumen Atendidas: ${atendidasRows.length} cita(s) | Ingresos por atendidas: $${sumaAtendidas.toFixed(2)}`;
      } else {
        document.getElementById('inf-total').textContent = 'Sumatoria Total de Precios: [OCULTO]';
        document.getElementById('inf-atendidas-resumen').textContent =
          `Resumen Atendidas: ${atendidasRows.length} cita(s) | Ingresos por atendidas: [OCULTO]`;
      }
    }

    async function toggleAtendida(idSerAgen) {
      try {
        await api(`/api/citas/${idSerAgen}/toggle-atendida`, { method: 'POST' }, 'Trabajando... actualizando estado');
        await cargarInformeAgenda();
      } catch (err) {
        showToast(err.message);
      }
    }

    // ---------------- AGENDAR DESDE INFORME ----------------
    async function abrirAgendarSlot(fecha, hora) {
      state.agendarFecha = fecha;
      state.agendarHora = hora;
      state.agendarModo = 'AREA';
      cambiarTabAgenda('AREA');
      document.getElementById('ag-titulo').textContent = `📅 ${fecha} · 🕒 ${hora}`;

      try {
        const data = await api('/api/catalogos-agenda', {}, 'Trabajando... cargando catálogos');
        await poblarSelectClientesAgendar(state.clienteActual ? state.clienteActual.id : null, data.clientes);

        const selArea = document.getElementById('ag-area');
        selArea.innerHTML = '<option value="">-- Selecciona área --</option>';
        (data.areas || []).forEach(a => {
          selArea.innerHTML += `<option value="${a.id_area}">${esc(a.label)}</option>`;
        });
        document.getElementById('ag-serv-area').innerHTML = '';

        const selEmp = document.getElementById('ag-emp');
        selEmp.innerHTML = '<option value="">-- Selecciona empleado --</option>';
        (data.empleados || []).forEach(e => {
          selEmp.innerHTML += `<option value="${e.id_empleado}">${esc(e.label)}</option>`;
        });
        document.getElementById('ag-serv-emp').innerHTML = '';

        abrirModal('modal-agendar');
      } catch (err) {
        showToast(err.message);
      }
    }

    async function poblarSelectClientesAgendar(selectId = null, clientesLista = null) {
      let lista = clientesLista;
      if (!lista) {
        const data = await api('/api/catalogos-agenda', {}, 'Trabajando... actualizando clientes');
        lista = data.clientes || [];
      }
      const sel = document.getElementById('ag-cliente');
      sel.innerHTML = '<option value="">-- Selecciona cliente --</option>';
      lista.forEach(c => {
        const opt = document.createElement('option');
        opt.value = c.id_cliente;
        opt.textContent = c.label;
        if (selectId && Number(selectId) === Number(c.id_cliente)) {
          opt.selected = true;
        }
        sel.appendChild(opt);
      });
    }

    function abrirRegistroDesdeAgenda() {
      abrirRegistro();
    }

    function cambiarTabAgenda(modo) {
      state.agendarModo = modo;
      document.getElementById('tab-area').classList.toggle('active', modo === 'AREA');
      document.getElementById('tab-emp').classList.toggle('active', modo === 'EMP');
      document.getElementById('panel-por-area').style.display = modo === 'AREA' ? 'block' : 'none';
      document.getElementById('panel-por-emp').style.display = modo === 'EMP' ? 'block' : 'none';
    }

    async function cargarServiciosPorArea() {
      const idArea = document.getElementById('ag-area').value;
      const sel = document.getElementById('ag-serv-area');
      sel.innerHTML = '';
      if (!idArea) return;
      try {
        const data = await api(`/api/servicios?id_area=${encodeURIComponent(idArea)}`);
        (data.servicios || []).forEach(s => {
          sel.innerHTML += `<option value="${s.id_servicio}">${esc(s.label)}</option>`;
        });
      } catch (err) {
        showToast(err.message);
      }
    }

    async function cargarServiciosPorEmpleado() {
      const idEmp = document.getElementById('ag-emp').value;
      const sel = document.getElementById('ag-serv-emp');
      sel.innerHTML = '';
      if (!idEmp) return;
      try {
        const data = await api(`/api/servicios?id_empleado=${encodeURIComponent(idEmp)}`);
        (data.servicios || []).forEach(s => {
          sel.innerHTML += `<option value="${s.id_servicio}">${esc(s.label)}</option>`;
        });
      } catch (err) {
        showToast(err.message);
      }
    }

    async function confirmarAgendar() {
      const idCliente = document.getElementById('ag-cliente').value;
      if (!idCliente) {
        showToast('Selecciona un cliente.');
        return;
      }

      let idServicio = '';
      let idEmpleado = null;

      if (state.agendarModo === 'AREA') {
        idServicio = document.getElementById('ag-serv-area').value;
        if (!idServicio) {
          showToast('Selecciona área y servicio.');
          return;
        }
      } else {
        idEmpleado = document.getElementById('ag-emp').value;
        idServicio = document.getElementById('ag-serv-emp').value;
        if (!idEmpleado || !idServicio) {
          showToast('Selecciona empleado y servicio.');
          return;
        }
      }

      try {
        const data = await api('/api/agenda', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            id_cliente: Number(idCliente),
            fecha: state.agendarFecha,
            hora: state.agendarHora,
            id_servicio: Number(idServicio),
            id_empleado: idEmpleado ? Number(idEmpleado) : null,
          }),
        }, 'Trabajando... agendando cita');

        cerrarModal('modal-agendar');
        showToast(data.message || 'Cita agendada.');
        await cargarInformeAgenda();
      } catch (err) {
        showToast(err.message);
      }
    }

    // ---------------- MODIFICAR / ELIMINAR CITA ----------------
    async function abrirModificarCita(idSerAgen) {
      state.modCitaId = idSerAgen;
      try {
        const data = await api(`/api/citas/${idSerAgen}`, {}, 'Trabajando... cargando datos de la cita');
        const c = data.cita;
        state.modServiciosCache = data.servicios || [];
        state.modEmpActual = c.id_empleado;

        document.getElementById('mod-cliente').textContent = `👤 ${c.cliente}`;
        document.getElementById('mod-celular').textContent = `📱 ${c.celular}`;
        document.getElementById('mod-fecha').value = c.fecha_reserva;
        document.getElementById('mod-hora').value = c.hora;
        document.getElementById('mod-precio').value = Number(c.precio || 0).toFixed(2);
        document.getElementById('mod-atendida').checked = (c.atendido || 'NO').toUpperCase() === 'SI';

        const selServ = document.getElementById('mod-serv');
        selServ.innerHTML = '';
        state.modServiciosCache.forEach(s => {
          const opt = document.createElement('option');
          opt.value = s.id_servicio;
          opt.textContent = s.label;
          if (Number(s.id_servicio) === Number(c.id_servicio)) opt.selected = true;
          selServ.appendChild(opt);
        });

        await cargarEmpleadosMod(c.id_servicio, c.id_empleado);
        abrirModal('modal-modificar');
      } catch (err) {
        showToast(err.message);
      }
    }

    async function cargarEmpleadosMod(idServicio, preferredEmpId = null) {
      const selEmp = document.getElementById('mod-emp');
      selEmp.innerHTML = '';
      if (!idServicio) return;
      const data = await api(`/api/empleados-servicio?id_servicio=${encodeURIComponent(idServicio)}`);
      (data.empleados || []).forEach(e => {
        const opt = document.createElement('option');
        opt.value = e.id_empleado;
        opt.textContent = e.label;
        if (preferredEmpId && Number(e.id_empleado) === Number(preferredEmpId)) {
          opt.selected = true;
        }
        selEmp.appendChild(opt);
      });
    }

    async function onChangeModServicio() {
      const idServ = Number(document.getElementById('mod-serv').value);
      const found = state.modServiciosCache.find(s => Number(s.id_servicio) === idServ);
      if (found) {
        document.getElementById('mod-precio').value = Number(found.precio || 0).toFixed(2);
      }
      await cargarEmpleadosMod(idServ, state.modEmpActual);
    }

    async function guardarModificacion() {
      const fecha = document.getElementById('mod-fecha').value.trim();
      const hora = document.getElementById('mod-hora').value.trim();
      const idServicio = Number(document.getElementById('mod-serv').value);
      const idEmpleado = Number(document.getElementById('mod-emp').value);
      const precio = Number(document.getElementById('mod-precio').value);
      const atendido = document.getElementById('mod-atendida').checked ? 'SI' : 'NO';

      if (!fecha || !hora || !idServicio || !idEmpleado || Number.isNaN(precio)) {
        showToast('Completa todos los campos correctamente.');
        return;
      }

      try {
        const data = await api(`/api/citas/${state.modCitaId}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            fecha, hora, id_servicio: idServicio, id_empleado: idEmpleado, precio, atendido
          }),
        }, 'Trabajando... guardando cambios');

        cerrarModal('modal-modificar');
        showToast(data.message || 'Cita modificada.');
        await cargarInformeAgenda();
      } catch (err) {
        showToast(err.message);
      }
    }

    async function eliminarCita() {
      if (!confirm('¿Borrar esta cita?')) return;
      try {
        const data = await api(`/api/citas/${state.modCitaId}`, {
          method: 'DELETE',
        }, 'Trabajando... eliminando cita');

        cerrarModal('modal-modificar');
        showToast(data.message || 'Cita eliminada.');
        await cargarInformeAgenda();
      } catch (err) {
        showToast(err.message);
      }
    }

    function esc(str) {
      return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    mostrarInicio();
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/clientes", methods=["POST"])
@handle_db_errors
def crear_cliente():
    payload = request.get_json(force=True) or {}
    celular = (payload.get("celular") or "").strip()
    alias = (payload.get("alias") or "").strip()
    nombre = (payload.get("nombre") or "").strip()
    cumple = (payload.get("cumple") or "").strip()

    if not celular or not nombre:
        return jsonify({"ok": False, "error": "Celular y nombre son obligatorios."}), 400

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

    return jsonify({
        "ok": True,
        "cliente": {
            "id": id_cli,
            "celular": celular,
            "nombre": nombre_final,
        },
    })


@app.route("/api/galeria", methods=["GET"])
@handle_db_errors
def obtener_galeria():
    id_serv = (request.args.get("id_servicio") or "").strip()
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
        servicios = [
            {"id_servicio": r[0], "nom_servicio": r[1], "estilo": r[2]}
            for r in cur.fetchall()
        ]

        if id_serv:
            cur.execute(
                """
                SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado,
                       g.doc_atras, g.descripcion, g.fecha
                FROM galeria g
                JOIN servicio s ON g.id_servicio = s.id_servicio
                WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                ORDER BY g.id_galeria DESC
                """,
                (int(id_serv),),
            )
        else:
            cur.execute(
                """
                SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado,
                       g.doc_atras, g.descripcion, g.fecha
                FROM galeria g
                JOIN servicio s ON g.id_servicio = s.id_servicio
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


@app.route("/api/agenda", methods=["GET"])
@handle_db_errors
def obtener_agenda():
    fecha = (request.args.get("fecha") or "").strip()
    if not fecha:
        fecha = datetime.date.today().strftime("%Y-%m-%d")

    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT sa.id_ser_agen, sa.hora, s.nom_servicio,
                   e.nombres || ' ' || e.apellidos,
                   c.nombre_apellido, sa.precio,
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
            SELECT SUM(sa.precio) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.fecha_reserva = %s
            """,
            (fecha,),
        )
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
        cur.execute(
            "SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC"
        )
        clientes = [
            {"id_cliente": r[0], "label": f"{r[1]} - {r[2]}"}
            for r in cur.fetchall()
        ]

        cur.execute(
        """
        SELECT id_area, nom_area, nom_departamento
        FROM area
        WHERE UPPER(COALESCE(nom_area, '')) LIKE '%%OPERATIV%%'
          OR UPPER(COALESCE(nom_departamento, '')) LIKE '%%SERVICI%%'
        ORDER BY nom_area ASC, nom_departamento ASC
        """
        )
        areas = [
            {"id_area": r[0], "label": f"{r[1]} - {r[2] or 'General'}"}
            for r in cur.fetchall()
        ]

        cur.execute(
            "SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC, apellidos ASC"
        )
        empleados = [
            {"id_empleado": r[0], "label": f"{r[1]} {r[2]}"}
            for r in cur.fetchall()
        ]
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
            cur.execute(
                "SELECT id_servicio, nom_servicio, estilo, precio "
                "FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC",
                (int(id_area),),
            )
        elif id_emp:
            cur.execute(
                """
                SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio
                FROM servicio s
                JOIN empleado_servicio es ON s.id_servicio = es.id_servicio
                WHERE es.id_empleado = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
                ORDER BY s.nom_servicio ASC
                """,
                (int(id_emp),),
            )
        else:
            cur.execute(
                "SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC"
            )

        servicios = [
            {
                "id_servicio": r[0],
                "precio": float(r[3] or 0.0),
                "label": f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}",
            }
            for r in cur.fetchall()
        ]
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
        cur.execute(
            """
            SELECT e.id_empleado, e.nombres || ' ' || e.apellidos
            FROM empleado e
            JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
            WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
            ORDER BY e.nombres ASC, e.apellidos ASC
            """,
            (int(id_serv),),
        )
        empleados = [{"id_empleado": r[0], "label": r[1]} for r in cur.fetchall()]
    finally:
        conn.close()

    return jsonify({"ok": True, "empleados": empleados})


def _empleado_ocupado(cur, id_emp, fecha, hora, excluir_id_ser=None):
    if excluir_id_ser is not None:
        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
              AND sa.id_ser_agen <> %s
            """,
            (id_emp, fecha, hora, excluir_id_ser),
        )
    else:
        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
            """,
            (id_emp, fecha, hora),
        )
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
        return jsonify({"ok": False, "error": "Faltan datos para agendar la cita."}), 400

    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s
            """,
            (int(id_cli), fecha),
        )
        if cur.fetchone()[0] >= 3:
            return jsonify({"ok": False, "error": "Límite alcanzado: máximo 3 servicios por día por cliente."}), 400

        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s
            """,
            (int(id_cli), fecha, hora),
        )
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "El cliente ya tiene una cita agendada en esta hora."}), 400

        cur.execute("SELECT precio FROM servicio WHERE id_servicio = %s", (int(id_serv),))
        r_prec = cur.fetchone()
        if not r_prec:
            return jsonify({"ok": False, "error": "Servicio no encontrado."}), 404
        precio = float(r_prec[0] or 0.0)

        emp_asignado = int(id_emp) if id_emp else None
        if emp_asignado is None:
            cur.execute(
                """
                SELECT e.id_empleado FROM empleado e
                JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
                """,
                (int(id_serv),),
            )
            for cand in [r[0] for r in cur.fetchall()]:
                if not _empleado_ocupado(cur, cand, fecha, hora):
                    emp_asignado = cand
                    break
            if emp_asignado is None:
                return jsonify({"ok": False, "error": "No hay empleado disponible para este servicio."}), 409
        else:
            if _empleado_ocupado(cur, emp_asignado, fecha, hora):
                return jsonify({"ok": False, "error": "El empleado seleccionado ya está ocupado a esa hora."}), 409

        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "SELECT id_agenda FROM agenda WHERE id_cliente = %s AND fecha_reserva = %s "
            "ORDER BY id_agenda DESC LIMIT 1",
            (int(id_cli), fecha),
        )
        r_ag = cur.fetchone()
        if r_ag:
            id_ag = r_ag[0]
            cur.execute(
                """
                INSERT INTO servicios_agendados
                    (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                VALUES (%s, %s, %s, %s, %s, 'NO')
                """,
                (id_ag, int(id_serv), emp_asignado, hora, precio),
            )
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_ag,))
            sub = float(cur.fetchone()[0] or 0.0)
            cur.execute("UPDATE agenda SET total = %s WHERE id_agenda = %s", (sub, id_ag))
        else:
            cur.execute(
                """
                INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina)
                VALUES (%s, %s, %s, %s, 0) RETURNING id_agenda
                """,
                (int(id_cli), fs, fecha, precio),
            )
            id_ag = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO servicios_agendados
                    (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                VALUES (%s, %s, %s, %s, %s, 'NO')
                """,
                (id_ag, int(id_serv), emp_asignado, hora, precio),
            )

        conn.commit()
    finally:
        conn.close()

    return jsonify({"ok": True, "message": f"Cita agendada para las {hora}."})


@app.route("/api/citas/<int:id_ser_agen>/toggle-atendida", methods=["POST"])
@handle_db_errors
def toggle_atendida(id_ser_agen):
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute("SELECT atendido FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada."}), 404
        nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
        cur.execute(
            "UPDATE servicios_agendados SET atendido = %s WHERE id_ser_agen = %s",
            (nuevo, id_ser_agen),
        )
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
        cur.execute(
            """
            SELECT sa.id_agenda, sa.id_servicio, sa.id_empleado, sa.hora, sa.precio,
                   a.fecha_reserva, c.nombre_apellido, c.nro_celular, sa.atendido
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            JOIN cliente c ON a.id_cliente = c.id_cliente
            WHERE sa.id_ser_agen = %s
            """,
            (id_ser_agen,),
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Cita no encontrada."}), 404

        cur.execute(
            "SELECT id_servicio, nom_servicio, estilo, precio FROM servicio ORDER BY nom_servicio ASC"
        )
        servicios = [
            {
                "id_servicio": s[0],
                "precio": float(s[3] or 0.0),
                "label": f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}",
            }
            for s in cur.fetchall()
        ]
    finally:
        conn.close()

    return jsonify({
        "ok": True,
        "cita": {
            "id_ser_agen": id_ser_agen,
            "id_agenda": row[0],
            "id_servicio": row[1],
            "id_empleado": row[2],
            "hora": row[3],
            "precio": float(row[4] or 0.0),
            "fecha_reserva": str(row[5]),
            "cliente": row[6],
            "celular": row[7],
            "atendido": (row[8] or "NO").upper(),
        },
        "servicios": servicios,
    })


@app.route("/api/citas/<int:id_ser_agen>", methods=["PUT"])
@handle_db_errors
def actualizar_cita(id_ser_agen):
    payload = request.get_json(force=True) or {}
    nf = (payload.get("fecha") or "").strip()
    nh = (payload.get("hora") or "").strip()
    ns = payload.get("id_servicio")
    ne = payload.get("id_empleado")
    np = float(payload.get("precio", 0.0))
    na = "SI" if (payload.get("atendido") or "NO").upper() == "SI" else "NO"

    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT sa.id_agenda, a.id_cliente, a.propina
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_ser_agen = %s
            """,
            (id_ser_agen,),
        )
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada."}), 404

        id_agenda, id_cli, propina = base

        if _empleado_ocupado(cur, int(ne), nf, nh, excluir_id_ser=id_ser_agen):
            return jsonify({"ok": False, "error": "Empleado ocupado en esa fecha/hora."}), 409

        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.hora = %s
              AND sa.id_ser_agen <> %s
            """,
            (id_cli, nf, nh, id_ser_agen),
        )
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente ya tiene cita en la misma fecha/hora."}), 409

        cur.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE a.id_cliente = %s AND a.fecha_reserva = %s AND sa.id_servicio = %s
              AND sa.id_ser_agen <> %s
            """,
            (id_cli, nf, int(ns), id_ser_agen),
        )
        if cur.fetchone()[0] > 0:
            return jsonify({"ok": False, "error": "Cliente duplica el mismo servicio en la misma fecha."}), 409

        cur.execute(
            """
            UPDATE servicios_agendados
            SET id_servicio = %s, id_empleado = %s, hora = %s, precio = %s, atendido = %s
            WHERE id_ser_agen = %s
            """,
            (int(ns), int(ne), nh, np, na, id_ser_agen),
        )
        cur.execute("UPDATE agenda SET fecha_reserva = %s WHERE id_agenda = %s", (nf, id_agenda))
        cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        sub = float(cur.fetchone()[0] or 0.0)
        cur.execute(
            "UPDATE agenda SET total = %s WHERE id_agenda = %s",
            (sub + float(propina or 0.0), id_agenda),
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify({"ok": True, "message": "Cita modificada."})


@app.route("/api/citas/<int:id_ser_agen>", methods=["DELETE"])
@handle_db_errors
def borrar_cita(id_ser_agen):
    conn = conectar_bd()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT sa.id_agenda, a.propina
            FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_ser_agen = %s
            """,
            (id_ser_agen,),
        )
        base = cur.fetchone()
        if not base:
            return jsonify({"ok": False, "error": "Cita no encontrada."}), 404

        id_agenda, propina = base
        cur.execute("DELETE FROM servicios_agendados WHERE id_ser_agen = %s", (id_ser_agen,))
        cur.execute("SELECT COUNT(*) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
        rest = cur.fetchone()[0]
        if rest == 0:
            cur.execute("DELETE FROM agenda WHERE id_agenda = %s", (id_agenda,))
        else:
            cur.execute("SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda = %s", (id_agenda,))
            st = float(cur.fetchone()[0] or 0.0)
            cur.execute(
                "UPDATE agenda SET total = %s WHERE id_agenda = %s",
                (st + float(propina or 0.0), id_agenda),
            )
        conn.commit()
    finally:
        conn.close()

    return jsonify({"ok": True, "message": "Cita eliminada."})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)

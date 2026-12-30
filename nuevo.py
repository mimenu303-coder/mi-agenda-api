import os
from flask import Flask, jsonify, render_template_string, request
import psycopg2

app = Flask(__name__)

# Lee la cadena de conexión desde Render (Variables de Entorno).
# Si no existe, usa un texto vacío para no exponer credenciales en el código.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def normalizar_url_neon(url: str) -> str:
    """
    - FUNCION: normalizar_url_neon
    - PROCESO: Quita parámetros que algunos drivers rechazan (como channel_binding)
      y asegura que exista sslmode=require para conexiones cifradas a Neon.
    - RESULTADO: Devuelve una cadena de conexión limpia lista para psycopg2.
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
    - PROCESO: Valida que exista DATABASE_URL y abre una conexión segura (SSL)
      hacia la base de datos PostgreSQL alojada en Neon.
    - RESULTADO: Devuelve un objeto de conexión activo para ejecutar consultas SQL.
    """
    url = normalizar_url_neon(DATABASE_URL)
    if not url:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(url, sslmode="require", connect_timeout=10)


MENU_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BAR SAP — Menú</title>
  <style>
    body { margin: 0; padding: 20px; background: #0e0b09; color: #f8fafc; font-family: system-ui, sans-serif; }
    .caja { max-width: 440px; margin: 0 auto; background: #16120e; border: 1px solid #f59e0b; border-radius: 16px; padding: 20px; }
    h2 { margin-top: 0; color: #fde68a; }
    .menu-op { padding: 12px; border-radius: 10px; margin-bottom: 10px; background: #241d16; }
    .activa { border: 1px solid #22c55e; }
    .bloqueada { opacity: 0.55; font-size: 13px; }
    label { display: block; font-size: 13px; margin-top: 10px; color: #c7b9a5; }
    input { width: 100%; box-sizing: border-box; padding: 10px; margin-top: 4px; border-radius: 8px; border: 1px solid #555; background: #0e0b09; color: #fff; }
    button { width: 100%; margin-top: 14px; padding: 12px; border-radius: 10px; border: none; background: #f59e0b; color: #070605; font-weight: 800; cursor: pointer; }
    #msg { margin-top: 12px; font-size: 13px; color: #86efac; white-space: pre-wrap; }
    a { color: #fde68a; display: inline-block; margin-top: 14px; font-size: 13px; }
  </style>
</head>
<body>
  <div class="caja">
    <h2>Menú BAR SAP</h2>

    <div class="menu-op activa">
      <strong>Opción 1: Registrarse</strong> (activa)
      <form id="form-registro">
        <label>Celular * <input id="celular" required placeholder="0414-0000000" /></label>
        <label>Alias <input id="alias" placeholder="Opcional" /></label>
        <label>Nombre y Apellido * <input id="nombre" required placeholder="Ana Gómez" /></label>
        <label>Cumpleaños <input id="cumple" placeholder="15 de Mayo" /></label>
        <button type="submit">Guardar en Neon</button>
      </form>
      <div id="msg"></div>
    </div>

    <div class="menu-op bloqueada">Opción 2: Informe de Agenda (pendiente en esta prueba)</div>
    <div class="menu-op bloqueada">Opción 3: Galería / Revista (pendiente en esta prueba)</div>

    <a href="/">← Volver a index.html</a>
  </div>

  <script>
    document.getElementById("form-registro").addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = document.getElementById("msg");
      msg.textContent = "Guardando...";
      const payload = {
        celular: document.getElementById("celular").value.trim(),
        alias: document.getElementById("alias").value.trim(),
        nombre: document.getElementById("nombre").value.trim(),
        cumple: document.getElementById("cumple").value.trim(),
      };
      try {
        const res = await fetch("/api/clientes", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "Error al registrar");
        msg.textContent = "Cliente creado con ID #" + data.cliente.id + ": " + data.cliente.nombre;
        e.target.reset();
      } catch (err) {
        msg.textContent = "Error: " + err.message;
      }
    });
  </script>
</body>
</html>
"""


@app.route("/")
def inicio():
    """
    - FUNCION: inicio
    - PROCESO: Lee el archivo index.html desde la misma carpeta que nuevo.py
      y lo envía al navegador cuando alguien entra a la raíz (/).
    - RESULTADO: Muestra la ventana inicial del portal en HTML (código 200).
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/api/salud")
def salud():
    """
    - FUNCION: salud
    - PROCESO: Intenta abrir y cerrar una conexión rápida con Neon para comprobar
      que el servidor y la base de datos están vivos.
    - RESULTADO: Devuelve un JSON indicando si la conexión fue exitosa.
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
    - PROCESO: Renderiza la pantalla del menú donde la Opción 1 (Registrarse)
      está habilitada para enviar datos al backend.
    - RESULTADO: Devuelve el HTML del menú en el navegador.
    """
    return render_template_string(MENU_HTML)


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    """
    - FUNCION: crear_cliente (Opción 1 del menú)
    - PROCESO: Recibe los datos del formulario en JSON, valida celular y nombre,
      arma el nombre final con alias si existe e inserta el registro en la tabla
      `cliente` de Neon.
    - RESULTADO: Devuelve JSON con `ok: True` y los datos del cliente creado
      (o un mensaje de error con su código HTTP si falla).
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

        return jsonify({
            "ok": True,
            "cliente": {"id": id_cliente, "celular": celular, "nombre": nombre_final},
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)
"""
BAR SAP — Versión Kivy (Android / iOS / Desktop)
Reemplaza Tkinter por Kivy y winsound por plyer.
Base de datos: Neon PostgreSQL (spa-bar)
"""

import os
import sys
import datetime
import base64
import io
import threading
import time

from kivy.app import App
from kivy.core.window import Window
from kivy.core.image import Image as CoreImage
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.image import Image
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.checkbox import CheckBox
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.utils import get_color_from_hex

try:
    import psycopg2
    HAS_PG = True
except ImportError:
    HAS_PG = False

try:
    from plyer import notification as plyer_notif, vibrator as plyer_vib
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False

try:
    from PIL import Image as PILImage, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ══════════════════════ TEMA ══════════════════════
BG_MAIN      = get_color_from_hex("#070605")
BG_CARD      = get_color_from_hex("#16120E")
BG_INPUT     = get_color_from_hex("#241D16")
FG_PRIMARY   = get_color_from_hex("#F8FAFC")
FG_SECONDARY = get_color_from_hex("#C7B9A5")
ACCENT       = get_color_from_hex("#F59E0B")
ACCENT_BRIGHT= get_color_from_hex("#FDE68A")
ACCENT2      = get_color_from_hex("#D97706")
SUCCESS      = get_color_from_hex("#22C55E")
WARN         = get_color_from_hex("#FBBF24")
DANGER       = get_color_from_hex("#DC2626")

TONOS_DISPONIBLES = ["Beep Corto", "Beep Doble", "Alarma Larga"]
TIEMPOS_ALARMA    = [60, 30, 15]


# ══════════════════════ DB ══════════════════════
RAW_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://neondb_owner:npg_5aHTnMtDIE9L@ep-dark-silence-b6qgi4e0-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
)

def _normalizar_url_neon(url):
    limpia = (url or "").strip()
    for p in ("&channel_binding=require", "?channel_binding=require", "channel_binding=require"):
        limpia = limpia.replace(p, "")
    if limpia and "sslmode=require" not in limpia:
        limpia += ("&" if "?" in limpia else "?") + "sslmode=require"
    return limpia

DATABASE_URL = _normalizar_url_neon(RAW_DATABASE_URL)

def conectar_bd():
    if not HAS_PG:
        raise RuntimeError("psycopg2 no instalado.")
    return psycopg2.connect(DATABASE_URL, sslmode="require", connect_timeout=10)


# ══════════════════════ HELPERS UI ══════════════════════
def show_info(titulo, mensaje, on_close=None):
    content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
    scroll = ScrollView(size_hint=(1, 1))
    scroll.add_widget(Label(text=mensaje, color=FG_PRIMARY, font_size=dp(13),
                            size_hint_y=None, text_size=(dp(280), None),
                            halign="left", valign="top"))
    content.add_widget(scroll)

    def _close(*a):
        pop.dismiss()
        if on_close: on_close()

    content.add_widget(Button(text="OK", size_hint_y=None, height=dp(44),
                              background_normal="", background_color=ACCENT,
                              color=BG_MAIN, bold=True, on_release=_close))
    pop = Popup(title=titulo, content=content, size_hint=(0.9, None),
                height=dp(280), title_color=FG_PRIMARY,
                background_color=BG_CARD, separator_color=ACCENT2)
    pop.open()
    return pop


def show_confirm(titulo, mensaje, on_yes, on_no=None):
    content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
    content.add_widget(Label(text=mensaje, color=FG_PRIMARY, font_size=dp(13),
                             text_size=(dp(280), None), halign="left", valign="top",
                             size_hint_y=None, height=dp(90)))
    row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))

    def _yes(*a):
        pop.dismiss()
        on_yes()

    def _no(*a):
        pop.dismiss()
        if on_no: on_no()

    row.add_widget(Button(text="Sí", background_normal="", background_color=SUCCESS,
                          color=(1,1,1,1), bold=True, on_release=_yes))
    row.add_widget(Button(text="No", background_normal="", background_color=BG_CARD,
                          color=FG_PRIMARY, bold=True, on_release=_no))
    content.add_widget(row)
    pop = Popup(title=titulo, content=content, size_hint=(0.9, None),
                height=dp(240), title_color=FG_PRIMARY,
                background_color=BG_CARD, separator_color=ACCENT2)
    pop.open()
    return pop


def boton(texto, on_release, color=None, color_texto=None, alto=48):
    color = color or ACCENT
    color_texto = color_texto or BG_MAIN
    b = Button(text=texto, size_hint_y=None, height=dp(alto),
               background_normal="", background_color=color,
               color=color_texto, font_size=dp(14), bold=True)
    b.bind(on_release=lambda *a: on_release())
    return b


def campo(label_text, hint="", password=False):
    box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(72), spacing=dp(2))
    box.add_widget(Label(text=label_text, color=FG_SECONDARY, font_size=dp(11),
                         size_hint_y=None, height=dp(18), halign="left"))
    ti = TextInput(hint_text=hint, multiline=False, password=password,
                   background_color=BG_INPUT, foreground_color=FG_PRIMARY,
                   cursor_color=ACCENT, font_size=dp(15),
                   size_hint_y=None, height=dp(46))
    box.add_widget(ti)
    box.entrada = ti
    return box


class HeaderBar(BoxLayout):
    """Barra superior con botón ← y título."""
    def __init__(self, titulo="", on_back=None, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(56),
                         padding=(dp(6), dp(6)), spacing=dp(4), **kw)
        with self.canvas.before:
            Color(*BG_CARD)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)
        if on_back:
            b = Button(text="←", size_hint=(None, 1), width=dp(44),
                       background_normal="", background_color=BG_CARD,
                       color=ACCENT_BRIGHT, font_size=dp(20), bold=True)
            b.bind(on_release=lambda *a: on_back())
            self.add_widget(b)
        self.add_widget(Label(text=titulo, color=ACCENT_BRIGHT,
                              font_size=dp(16), bold=True))

    def _upd(self, *a):
        self._rect.pos = self.pos
        self._rect.size = self.size


def pantalla_base(titulo, on_back):
    """Devuelve (root BoxLayout vertical, body BoxLayout scrolleable)."""
    root = BoxLayout(orientation="vertical")
    with root.canvas.before:
        Color(*BG_MAIN)
        r = Rectangle(pos=root.pos, size=root.size)
    root.bind(pos=lambda *a: setattr(r, "pos", root.pos),
              size=lambda *a: setattr(r, "size", root.size))

    root.add_widget(HeaderBar(titulo=titulo, on_back=on_back))

    scroll = ScrollView(size_hint=(1, 1))
    body = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8),
                     padding=(dp(14), dp(10)))
    body.bind(minimum_height=body.setter("height"))
    scroll.add_widget(body)
    root.add_widget(scroll)
    return root, body


# ══════════════════════ PANTALLAS ══════════════════════
class InicioScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="inicio", **kw)
        self.app = app

    def on_pre_enter(self, *a):
        self.clear_widgets()
        root = BoxLayout(orientation="vertical")
        with root.canvas.before:
            Color(*BG_MAIN)
            r = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *x: setattr(r, "pos", root.pos),
                  size=lambda *x: setattr(r, "size", root.size))

        # Fondo imagen (si se eligió)
        if self.app.bg_image_path and os.path.exists(self.app.bg_image_path):
            img = Image(source=self.app.bg_image_path, allow_stretch=True,
                        keep_ratio=False, opacity=0.28)
            root.add_widget(img)

        box = BoxLayout(orientation="vertical", padding=dp(20), spacing=dp(8))
        box.add_widget(Label(text="✂  BAR SAP", color=ACCENT_BRIGHT,
                             font_size=dp(28), bold=True, size_hint_y=None, height=dp(50)))
        box.add_widget(Label(text="Barbería · Spa · Peluquería", color=ACCENT,
                             font_size=dp(12), bold=True, size_hint_y=None, height=dp(22)))
        box.add_widget(Label(text="Neon PostgreSQL · spa-bar", color=FG_SECONDARY,
                             font_size=dp(10), size_hint_y=None, height=dp(20)))

        if self.app.cliente_actual:
            box.add_widget(Label(text=f"👤  {self.app.cliente_actual['nombre']}",
                                 color=ACCENT_BRIGHT, font_size=dp(13), bold=True,
                                 size_hint_y=None, height=dp(28)))
            box.add_widget(Label(text=f"📱  {self.app.cliente_actual['celular']}",
                                 color=FG_SECONDARY, font_size=dp(11),
                                 size_hint_y=None, height=dp(22)))

        box.add_widget(BoxLayout())  # spacer

        box.add_widget(boton("📝  REGISTRARSE",
                             lambda: self.app.go("registro")))
        box.add_widget(boton("📅  RESERVAS",
                             lambda: self.app.go("reservas"), color=ACCENT2,
                             color_texto=(1,1,1,1)))
        box.add_widget(boton("🖼  GALERÍA / REVISTA",
                             lambda: self.app.go("galeria"), color=BG_CARD,
                             color_texto=ACCENT_BRIGHT))
        box.add_widget(boton("📋  INFORME DE AGENDA",
                             lambda: self.app.go("informe"), color=BG_CARD,
                             color_texto=ACCENT_BRIGHT))

        if self.app.alarmas:
            activas = sum(1 for a in self.app.alarmas if a["activa"] and not a["disparada"])
            if activas:
                box.add_widget(Label(text=f"🔔  {activas} alarma(s) activa(s)",
                                     color=WARN, font_size=dp(11), italic=True,
                                     size_hint_y=None, height=dp(22)))

        box.add_widget(BoxLayout())

        texto_fondo = ("🖼  Cambiar fondo" if not self.app.bg_image_path
                       else "🖼  Fondo: " + os.path.basename(self.app.bg_image_path)[:22])
        box.add_widget(boton(texto_fondo, self.app.elegir_fondo, color=BG_CARD,
                             color_texto=FG_SECONDARY, alto=40))

        root.add_widget(box)
        self.add_widget(root)


class RegistroScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="registro", **kw)
        self.app = app

    def on_pre_enter(self, *a):
        self.clear_widgets()
        root, body = pantalla_base("📝  Registrarse",
                                   on_back=lambda: self.app.go("inicio"))

        self.c_celular = campo("Número de celular:")
        self.c_alias   = campo("Alias:")
        self.c_nombre  = campo("Nombre y Apellido:")
        self.c_cumple  = campo("Día Cumpleaños (ej: 15 de Mayo):")

        body.add_widget(self.c_celular)
        body.add_widget(self.c_alias)
        body.add_widget(self.c_nombre)
        body.add_widget(self.c_cumple)
        body.add_widget(boton("✅  CREAR CUENTA", self._guardar))
        body.add_widget(boton("←  Volver", lambda: self.app.go("inicio"),
                              color=BG_CARD, color_texto=ACCENT_BRIGHT, alto=40))

        self.add_widget(root)

    def _guardar(self):
        celular = self.c_celular.entrada.text.strip()
        alias = self.c_alias.entrada.text.strip()
        nombre = self.c_nombre.entrada.text.strip()
        cumple = self.c_cumple.entrada.text.strip()

        if not celular:
            show_info("Falta", "Debes ingresar tu número de celular.")
            return
        if not nombre:
            show_info("Falta", "Debes ingresar tu nombre.")
            return

        nombre_final = f"{nombre} ({alias})" if alias else nombre
        conn = None
        try:
            conn = conectar_bd()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO cliente (nro_celular, nombre_apellido, dia_cumpleanos)"
                " VALUES (%s, %s, %s) RETURNING id_cliente",
                (celular, nombre_final, cumple))
            id_cliente = cur.fetchone()[0]
            conn.commit()
            conn.close()
            self.app.cliente_actual = {"id": id_cliente, "celular": celular,
                                       "nombre": nombre_final}
            show_info("¡Listo!", f"Cuenta creada:\n{nombre_final}\n{celular}",
                      on_close=lambda: self.app.go("inicio"))
        except Exception as e:
            if conn:
                try: conn.rollback(); conn.close()
                except: pass
            show_info("Error", str(e))


class ReservasScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="reservas", **kw)
        self.app = app
        self.dict_clientes = {}
        self.dict_areas = {}
        self.dict_empleados = {}
        self.dict_serv_area = {}
        self.dict_serv_emp = {}

    def on_pre_enter(self, *a):
        self.clear_widgets()
        root, body = pantalla_base("📅  Reservas",
                                   on_back=lambda: self.app.go("inicio"))

        # Cliente
        body.add_widget(Label(text="Cliente:", color=FG_SECONDARY,
                              size_hint_y=None, height=dp(20), halign="left"))
        self.sp_cli = Spinner(text="(seleccione)", values=[], size_hint_y=None, height=dp(44),
                              background_normal="", background_color=BG_INPUT,
                              color=FG_PRIMARY)
        body.add_widget(self.sp_cli)

        self._cargar_clientes()
        if self.app.cliente_actual:
            for k in self.sp_cli.values:
                if self.app.cliente_actual["celular"] in k:
                    self.sp_cli.text = k
                    break

        # Fecha y hora
        body.add_widget(Label(text="Fecha:", color=FG_SECONDARY,
                              size_hint_y=None, height=dp(20), halign="left"))
        hoy = datetime.date.today()
        self.sp_fecha = Spinner(
            values=[(hoy + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)],
            text=(hoy).strftime("%Y-%m-%d"), size_hint_y=None, height=dp(44),
            background_normal="", background_color=BG_INPUT, color=FG_PRIMARY)
        body.add_widget(self.sp_fecha)

        body.add_widget(Label(text="Hora:", color=FG_SECONDARY,
                              size_hint_y=None, height=dp(20), halign="left"))
        self.sp_hora = Spinner(
            values=[f"{h:02d}:00" for h in range(8, 21)], text="10:00",
            size_hint_y=None, height=dp(44),
            background_normal="", background_color=BG_INPUT, color=FG_PRIMARY)
        body.add_widget(self.sp_hora)

        # Área / Empleado
        body.add_widget(Label(text="— Por Área —", color=ACCENT, bold=True,
                              size_hint_y=None, height=dp(26)))
        self.sp_area = Spinner(text="(área)", values=[], size_hint_y=None, height=dp(44),
                               background_normal="", background_color=BG_INPUT,
                               color=FG_PRIMARY)
        self.sp_area.bind(text=self._on_area)
        body.add_widget(self.sp_area)

        self.sp_serv_area = Spinner(text="(servicio)", values=[], size_hint_y=None, height=dp(44),
                                    background_normal="", background_color=BG_INPUT,
                                    color=FG_PRIMARY)
        body.add_widget(self.sp_serv_area)
        body.add_widget(boton("➕  Agregar al carrito",
                              self._agregar_serv_area, color=ACCENT2,
                              color_texto=(1,1,1,1), alto=42))

        body.add_widget(Label(text="— Por Empleado —", color=ACCENT, bold=True,
                              size_hint_y=None, height=dp(26)))
        self.sp_emp = Spinner(text="(empleado)", values=[], size_hint_y=None, height=dp(44),
                              background_normal="", background_color=BG_INPUT,
                              color=FG_PRIMARY)
        self.sp_emp.bind(text=self._on_emp)
        body.add_widget(self.sp_emp)

        self.sp_serv_emp = Spinner(text="(servicio)", values=[], size_hint_y=None, height=dp(44),
                                   background_normal="", background_color=BG_INPUT,
                                   color=FG_PRIMARY)
        body.add_widget(self.sp_serv_emp)
        body.add_widget(boton("➕  Agregar al carrito",
                              self._agregar_serv_emp, color=ACCENT2,
                              color_texto=(1,1,1,1), alto=42))

        # Carrito
        body.add_widget(Label(text="Carrito:", color=ACCENT, bold=True,
                              size_hint_y=None, height=dp(26)))
        self.lbl_carrito = Label(text="(vacío)", color=FG_SECONDARY, font_size=dp(12),
                                 size_hint_y=None, height=dp(90),
                                 text_size=(dp(360), None), halign="left", valign="top")
        body.add_widget(self.lbl_carrito)

        body.add_widget(boton("✅  CONFIRMAR RESERVA", self._confirmar))
        body.add_widget(boton("🗑  Vaciar carrito", self._vaciar, color=BG_CARD,
                              color_texto=FG_SECONDARY, alto=40))

        self._cargar_areas()
        self._cargar_empleados()
        self._refrescar_carrito()
        self.add_widget(root)

    # ── Cargas ──
    def _cargar_clientes(self):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC")
        filas = cur.fetchall()
        conn.close()
        self.dict_clientes = {f"{r[1]} - {r[2]}": r[0] for r in filas}
        self.sp_cli.values = list(self.dict_clientes.keys())

    def _cargar_areas(self):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT id_area, nom_area, nom_departamento FROM area ORDER BY nom_area ASC")
        filas = cur.fetchall()
        conn.close()
        self.dict_areas = {f"{r[1]} - {r[2] or 'General'}": r[0] for r in filas}
        self.sp_area.values = list(self.dict_areas.keys())

    def _cargar_empleados(self):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC")
        filas = cur.fetchall()
        conn.close()
        self.dict_empleados = {f"{r[1]} {r[2]}": r[0] for r in filas}
        self.sp_emp.values = list(self.dict_empleados.keys())

    def _on_area(self, sp, text):
        id_area = self.dict_areas.get(text)
        if not id_area: return
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo, precio "
                    "FROM servicio WHERE id_area = %s ORDER BY nom_servicio ASC",
                    (id_area,))
        filas = cur.fetchall()
        conn.close()
        self.dict_serv_area = {
            f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}": (r[0], float(r[3] or 0))
            for r in filas}
        self.sp_serv_area.values = list(self.dict_serv_area.keys())

    def _on_emp(self, sp, text):
        id_emp = self.dict_empleados.get(text)
        if not id_emp: return
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("""SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio
                       FROM servicio s
                       JOIN empleado_servicio es ON s.id_servicio = es.id_servicio
                       WHERE es.id_empleado = %s AND UPPER(COALESCE(es.activo,'SI'))='SI'
                       ORDER BY s.nom_servicio ASC""", (id_emp,))
        filas = cur.fetchall()
        conn.close()
        self.dict_serv_emp = {
            f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}": (r[0], float(r[3] or 0))
            for r in filas}
        self.sp_serv_emp.values = list(self.dict_serv_emp.keys())

    # ── Carrito ──
    def _empleado_ocupado(self, id_emp, fecha, hora, cursor=None):
        cerrar = False
        if cursor is None:
            conn = conectar_bd()
            cursor = conn.cursor()
            cerrar = True
        cursor.execute("""SELECT COUNT(*) FROM servicios_agendados sa
                          JOIN agenda a ON sa.id_agenda = a.id_agenda
                          WHERE sa.id_empleado=%s AND a.fecha_reserva=%s AND sa.hora=%s""",
                       (id_emp, fecha, hora))
        r = cursor.fetchone()[0] > 0
        if cerrar: conn.close()
        return r

    def _buscar_empleado_libre(self, id_servicio, fecha, hora):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("""SELECT e.id_empleado FROM empleado e
                       JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                       WHERE es.id_servicio=%s AND UPPER(COALESCE(es.activo,'SI'))='SI'""",
                    (id_servicio,))
        for (emp,) in cur.fetchall():
            if not self._empleado_ocupado(emp, fecha, hora, cur):
                conn.close()
                return emp
        conn.close()
        return None

    def _agregar_serv_area(self):
        if not self.sp_cli.text or self.sp_cli.text not in self.dict_clientes:
            show_info("Falta", "Selecciona el cliente."); return
        if self.sp_serv_area.text not in self.dict_serv_area:
            show_info("Falta", "Selecciona área y servicio."); return
        id_serv, precio = self.dict_serv_area[self.sp_serv_area.text]
        nombre_serv = self.sp_serv_area.text.split(" [")[0]
        fecha, hora = self.sp_fecha.text, self.sp_hora.text
        id_emp = self._buscar_empleado_libre(id_serv, fecha, hora)
        if not id_emp:
            show_info("Sin disponibilidad", f"No hay empleado libre a las {hora}.")
            return
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT nombres || ' ' || apellidos FROM empleado WHERE id_empleado=%s",
                    (id_emp,))
        nombre_emp = cur.fetchone()[0]
        conn.close()
        self._push_carrito(id_serv, nombre_serv, id_emp, nombre_emp, hora, precio, fecha)

    def _agregar_serv_emp(self):
        if not self.sp_cli.text or self.sp_cli.text not in self.dict_clientes:
            show_info("Falta", "Selecciona el cliente."); return
        if self.sp_emp.text not in self.dict_empleados or \
           self.sp_serv_emp.text not in self.dict_serv_emp:
            show_info("Falta", "Selecciona empleado y servicio."); return
        id_emp = self.dict_empleados[self.sp_emp.text]
        id_serv, precio = self.dict_serv_emp[self.sp_serv_emp.text]
        nombre_serv = self.sp_serv_emp.text.split(" [")[0]
        fecha, hora = self.sp_fecha.text, self.sp_hora.text
        if self._empleado_ocupado(id_emp, fecha, hora):
            show_info("Ocupado", f"{self.sp_emp.text} ya tiene cita a las {hora}.")
            return
        self._push_carrito(id_serv, nombre_serv, id_emp, self.sp_emp.text,
                           hora, precio, fecha)

    def _push_carrito(self, id_serv, nom_serv, id_emp, nom_emp, hora, precio, fecha):
        if len(self.app.carrito) >= 3:
            show_info("Límite", "Máximo 3 servicios por reserva."); return
        for it in self.app.carrito:
            if it["hora"] == hora:
                show_info("Hora ocupada", f"Ya hay un servicio a las {hora}."); return
            if it["id_servicio"] == id_serv:
                show_info("Duplicado", "Ese servicio ya está en el carrito."); return
        self.app.carrito.append({
            "id_servicio": id_serv, "nom_servicio": nom_serv,
            "id_empleado": id_emp, "nom_empleado": nom_emp,
            "hora": hora, "precio": precio, "fecha": fecha})
        self._refrescar_carrito()

    def _refrescar_carrito(self):
        if not self.app.carrito:
            self.lbl_carrito.text = "(vacío)"
            return
        lineas = [f"• {it['hora']}  {it['nom_servicio'][:20]}  ${it['precio']:.2f}"
                  for it in self.app.carrito]
        self.lbl_carrito.text = "\n".join(lineas)

    def _vaciar(self):
        self.app.carrito.clear()
        self._refrescar_carrito()

    def _confirmar(self):
        if not self.app.carrito:
            show_info("Carrito vacío", "Agrega al menos un servicio."); return
        id_cli = self.dict_clientes.get(self.sp_cli.text)
        if not id_cli:
            show_info("Falta", "Selecciona el cliente."); return
        fecha = self.app.carrito[0]["fecha"]
        subtotal = sum(it["precio"] for it in self.app.carrito)
        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("""INSERT INTO agenda (id_cliente, fecha_sistem, fecha_reserva, total, propina)
                       VALUES (%s,%s,%s,%s,0) RETURNING id_agenda""",
                    (id_cli, fs, fecha, subtotal))
        id_ag = cur.fetchone()[0]
        for it in self.app.carrito:
            cur.execute("""INSERT INTO servicios_agendados
                           (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                           VALUES (%s,%s,%s,%s,%s,'NO')""",
                        (id_ag, it["id_servicio"], it["id_empleado"],
                         it["hora"], it["precio"]))
        conn.commit()
        conn.close()

        def _alarmas():
            self.app.alarmas_pendientes = {
                "id_agenda": id_ag, "fecha": fecha,
                "hora": self.app.carrito[0]["hora"]}
            self.app.go("alarmas")

        def _skip():
            self.app.carrito.clear()
            self.app.go("inicio")

        show_info("Reserva confirmada",
                  f"Total: ${subtotal:.2f}\nFecha: {fecha}\n{len(self.app.carrito)} servicio(s)")
        show_confirm("Alarmas", "¿Configurar recordatorios para esta reserva?",
                     on_yes=_alarmas, on_no=_skip)


class AlarmasScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="alarmas", **kw)
        self.app = app
        self.checks = []

    def on_pre_enter(self, *a):
        self.clear_widgets()
        data = self.app.alarmas_pendientes
        if not data:
            self.app.go("inicio"); return

        root, body = pantalla_base("🔔  Alarmas",
                                   on_back=lambda: self.app.go("inicio"))
        body.add_widget(Label(text=f"Reserva del {data['fecha']} a las {data['hora']}",
                              color=ACCENT_BRIGHT, bold=True, font_size=dp(13),
                              size_hint_y=None, height=dp(28)))
        body.add_widget(Label(text="Activa hasta 3 recordatorios.",
                              color=FG_SECONDARY, italic=True, font_size=dp(11),
                              size_hint_y=None, height=dp(22)))

        self.checks = []
        for minutos in TIEMPOS_ALARMA:
            card = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(96),
                             padding=dp(8), spacing=dp(4))
            with card.canvas.before:
                Color(*BG_CARD)
                rect = Rectangle(pos=card.pos, size=card.size)
            card.bind(pos=lambda *a, r=rect, c=card: setattr(r, "pos", c.pos),
                      size=lambda *a, r=rect, c=card: setattr(r, "size", c.size))

            fila1 = BoxLayout(size_hint_y=None, height=dp(32))
            chk = CheckBox(size_hint=(None, 1), width=dp(32),
                           color=ACCENT, active=False)
            fila1.add_widget(chk)
            fila1.add_widget(Label(text=f"⏰ {minutos} min antes",
                                   color=FG_PRIMARY, bold=True, font_size=dp(13)))
            card.add_widget(fila1)

            fila2 = BoxLayout(size_hint_y=None, height=dp(40))
            sp = Spinner(values=TONOS_DISPONIBLES, text=TONOS_DISPONIBLES[0],
                         size_hint_y=None, height=dp(38),
                         background_normal="", background_color=BG_INPUT,
                         color=FG_PRIMARY)
            fila2.add_widget(sp)
            fila2.add_widget(boton("▶", lambda s=sp: self._probar(s.text),
                                   color=BG_INPUT, color_texto=ACCENT, alto=38))
            card.add_widget(fila2)

            body.add_widget(card)
            self.checks.append({"min": minutos, "chk": chk, "sp": sp})

        body.add_widget(boton("💾  GUARDAR ALARMAS", self._guardar))
        body.add_widget(boton("←  Omitir",
                              lambda: (self.app.carrito.clear(), self.app.go("inicio")),
                              color=BG_CARD, color_texto=FG_SECONDARY, alto=40))
        self.add_widget(root)

    def _probar(self, tono):
        # plyer no reproduce tonos personalizados; vibramos como feedback
        if HAS_PLYER:
            try:
                plyer_vib.vibrate(0.4)
                return
            except Exception:
                pass
        show_info("Tono", f"Probando: {tono}\n(en Android vibra)")

    def _guardar(self):
        data = self.app.alarmas_pendientes
        guardadas = 0
        for c in self.checks:
            if c["chk"].active:
                self.app.alarmas.append({
                    "id_agenda": data["id_agenda"],
                    "fecha_reserva": data["fecha"],
                    "hora_reserva": data["hora"],
                    "minutos_antes": c["min"],
                    "tono": c["sp"].text,
                    "activa": True,
                    "disparada": False})
                guardadas += 1
        self.app.carrito.clear()
        self.app.alarmas_pendientes = None
        show_info("Alarmas", f"{guardadas} recordatorio(s) guardado(s).")
        self.app.go("inicio")


class GaleriaScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="galeria", **kw)
        self.app = app
        self.items = []
        self.idx = 0
        self.sub_idx = 0
        self.vistas = []
        self.ev = None
        self.pausado = False
        self._serv_dict = {}

    def on_pre_enter(self, *a):
        self._detener()
        self.clear_widgets()
        root, body = pantalla_base("🖼  Galería / Revista",
                                   on_back=lambda: (self._detener(), self.app.go("inicio")))

        # Selector de servicio
        body.add_widget(Label(text="Servicio:", color=FG_SECONDARY,
                              size_hint_y=None, height=dp(20)))
        self.sp_serv = Spinner(text="-- Ver Todos --", values=[], size_hint_y=None,
                               height=dp(44), background_normal="",
                               background_color=BG_INPUT, color=FG_PRIMARY)
        body.add_widget(self.sp_serv)
        body.add_widget(boton("🔍  Buscar", self._cargar))

        # Panel de imagen (cuadrado)
        self.img = Image(source="", size_hint_y=None, height=dp(320),
                         allow_stretch=True, keep_ratio=True, opacity=0.3)
        body.add_widget(self.img)

        self.lbl_tag = Label(text="", color=ACCENT_BRIGHT, bold=True,
                             size_hint_y=None, height=dp(22))
        body.add_widget(self.lbl_tag)
        self.lbl_contador = Label(text="0/0", color=FG_SECONDARY,
                                  size_hint_y=None, height=dp(22))
        body.add_widget(self.lbl_contador)
        self.lbl_titulo = Label(text="", color=FG_PRIMARY, bold=True,
                                size_hint_y=None, height=dp(24),
                                text_size=(dp(360), None))
        body.add_widget(self.lbl_titulo)
        self.lbl_info = Label(text="", color=FG_SECONDARY, font_size=dp(11),
                              size_hint_y=None, height=dp(50),
                              text_size=(dp(360), None), halign="center")
        body.add_widget(self.lbl_info)

        nav = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        nav.add_widget(boton("◀", self._prev, color=BG_CARD,
                             color_texto=ACCENT_BRIGHT, alto=46))
        nav.add_widget(boton("▶", self._next, color=BG_CARD,
                             color_texto=ACCENT_BRIGHT, alto=46))
        body.add_widget(nav)
        body.add_widget(boton("⏸ Pausa / ▶ Reanudar", self._toggle_pausa,
                              color=BG_CARD, color_texto=ACCENT, alto=40))

        self._cargar_combo()
        self.add_widget(root)

    def on_leave(self, *a):
        self._detener()

    def _detener(self):
        if self.ev:
            self.ev.cancel()
            self.ev = None

    def _cargar_combo(self):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
        filas = cur.fetchall()
        conn.close()
        self._serv_dict = {f"{r[1]} [{r[2] or 'Estándar'}]": r[0] for r in filas}
        self.sp_serv.values = ["-- Ver Todos --"] + list(self._serv_dict.keys())

    def _cargar(self):
        self.pausado = False
        sel = self.sp_serv.text
        conn = conectar_bd()
        cur = conn.cursor()
        if sel == "-- Ver Todos --" or sel not in self._serv_dict:
            cur.execute("""SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado,
                                  g.doc_atras, g.descripcion, g.fecha
                           FROM galeria g
                           JOIN servicio s ON g.id_servicio = s.id_servicio
                           WHERE UPPER(COALESCE(g.activo,'SI'))='SI'
                           ORDER BY s.nom_servicio, g.id_galeria DESC""")
        else:
            cur.execute("""SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado,
                                  g.doc_atras, g.descripcion, g.fecha
                           FROM galeria g
                           JOIN servicio s ON g.id_servicio = s.id_servicio
                           WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo,'SI'))='SI'
                           ORDER BY g.id_galeria DESC""",
                        (self._serv_dict[sel],))
        self.items = cur.fetchall()
        conn.close()
        if not self.items:
            self.img.source = ""
            self.lbl_titulo.text = "[ Sin registros ]"
            self.lbl_tag.text = ""
            self.lbl_contador.text = "0/0"
            self.lbl_info.text = ""
            return
        self.idx = 0
        self._mostrar()

    def _mostrar(self):
        self._detener()
        item = self.items[self.idx]
        self.lbl_titulo.text = item[0]
        self.lbl_info.text = f"Estilo: {item[1] or '—'}   |   Fecha: {item[6] or '—'}\n{item[5] or '—'}"
        self.lbl_contador.text = f"{self.idx + 1}/{len(self.items)}"
        self.vistas = [(item[2], "1. FRENTE"), (item[3], "2. LADO"), (item[4], "3. ATRÁS")]
        self.sub_idx = 0
        self._render()
        if not self.pausado:
            self.ev = Clock.schedule_interval(self._rotar, 3.0)

    def _rotar(self, dt):
        if not self.vistas:
            return
        self.sub_idx = (self.sub_idx + 1) % len(self.vistas)
        self._render()

    def _render(self):
        if not self.vistas:
            return
        ruta, tag = self.vistas[self.sub_idx]
        self.lbl_tag.text = f"— {tag} —"
        texture = self._cargar_texture(ruta)
        if texture is None:
            self.img.texture = None
            self.img.source = ""
            self.lbl_tag.text = f"— {tag} — [Sin Toma]"
        else:
            self.img.texture = texture
            self.img.source = ""

    def _cargar_texture(self, valor):
        if not valor:
            return None
        texto = str(valor).strip()
        if not texto:
            return None
        # Base64
        b64 = None
        if texto.lower().startswith("data:image") and "," in texto:
            b64 = texto.split(",", 1)[1]
        elif len(texto) > 120 and not os.path.exists(texto):
            b64 = texto
        if b64:
            try:
                data = base64.b64decode(b64, validate=False)
                return CoreImage(io.BytesIO(data), ext="png").texture
            except Exception:
                pass
        # Ruta local
        candidatos = [texto, os.path.join(os.path.dirname(os.path.abspath(__file__)), texto)]
        for c in candidatos:
            if os.path.exists(c):
                try:
                    return CoreImage(c).texture
                except Exception:
                    pass
        return None

    def _prev(self):
        if not self.items: return
        self.idx = (self.idx - 1) % len(self.items)
        self._mostrar()

    def _next(self):
        if not self.items: return
        self.idx = (self.idx + 1) % len(self.items)
        self._mostrar()

    def _toggle_pausa(self):
        self.pausado = not self.pausado
        if self.pausado:
            self._detener()
        else:
            self.ev = Clock.schedule_interval(self._rotar, 3.0)


class InformeScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="informe", **kw)
        self.app = app
        self.orden = "HORA"
        self.solo_atendidas = False
        self.ver_precios = True
        self.fecha = datetime.date.today().strftime("%Y-%m-%d")

    def on_pre_enter(self, *a):
        self.clear_widgets()
        root, body = pantalla_base("📋  Informe de Agenda",
                                   on_back=lambda: self.app.go("inicio"))

        # Filtros
        hoy = datetime.date.today()
        self.sp_fecha = Spinner(
            values=[(hoy + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(5)],
            text=self.fecha, size_hint_y=None, height=dp(40),
            background_normal="", background_color=BG_INPUT, color=FG_PRIMARY)
        self.sp_fecha.bind(text=lambda sp, t: (setattr(self, "fecha", t), self._cargar()))
        body.add_widget(self.sp_fecha)

        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        row.add_widget(boton(self._txt_orden(), self._toggle_orden,
                             color=BG_CARD, color_texto=ACCENT_BRIGHT, alto=42))
        row.add_widget(boton(self._txt_atend(), self._toggle_atend,
                             color=BG_CARD, color_texto=WARN, alto=42))
        row.add_widget(boton("$", self._toggle_precios,
                             color=BG_CARD, color_texto=ACCENT, alto=42))
        body.add_widget(row)

        # Tabla
        self.tabla = GridLayout(cols=6, size_hint_y=None, spacing=dp(2))
        self.tabla.bind(minimum_height=self.tabla.setter("height"))
        for t in ["Atend", "Hora", "Servicio", "Empleado", "Cliente", "Precio"]:
            self.tabla.add_widget(Label(text=t, color=ACCENT_BRIGHT, bold=True,
                                        font_size=dp(10), size_hint_y=None, height=dp(28)))
        body.add_widget(self.tabla)

        self.lbl_totales = Label(text="", color=ACCENT_BRIGHT, bold=True,
                                 size_hint_y=None, height=dp(24), font_size=dp(12))
        body.add_widget(self.lbl_totales)
        self.lbl_resumen = Label(text="", color=WARN, italic=True,
                                 size_hint_y=None, height=dp(22), font_size=dp(11))
        body.add_widget(self.lbl_resumen)

        self.add_widget(root)
        self._cargar()

    def _txt_orden(self): return "🔀 " + self.orden
    def _txt_atend(self): return "👁 " + ("ATENDIDAS" if self.solo_atendidas else "TODAS")

    def _toggle_orden(self):
        self.orden = "EMPLEADO" if self.orden == "HORA" else "HORA"
        self._cargar()

    def _toggle_atend(self):
        self.solo_atendidas = not self.solo_atendidas
        self._cargar()

    def _toggle_precios(self):
        self.ver_precios = not self.ver_precios
        self._cargar()

    def _cargar(self):
        # limpiar filas (deja solo header)
        while len(self.tabla.children) > 6:
            self.tabla.remove_widget(self.tabla.children[0])

        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("""SELECT sa.id_ser_agen, sa.hora, s.nom_servicio,
                              e.nombres||' '||e.apellidos, c.nombre_apellido,
                              sa.precio, e.id_empleado, sa.atendido
                       FROM servicios_agendados sa
                       JOIN agenda a ON sa.id_agenda = a.id_agenda
                       JOIN servicio s ON sa.id_servicio = s.id_servicio
                       JOIN empleado e ON sa.id_empleado = e.id_empleado
                       JOIN cliente c ON a.id_cliente = c.id_cliente
                       WHERE a.fecha_reserva = %s
                       ORDER BY sa.hora ASC""", (self.fecha,))
        rows = cur.fetchall()
        cur.execute("""SELECT SUM(sa.precio) FROM servicios_agendados sa
                       JOIN agenda a ON sa.id_agenda = a.id_agenda
                       WHERE a.fecha_reserva=%s""", (self.fecha,))
        total = float(cur.fetchone()[0] or 0.0)
        conn.close()

        if self.solo_atendidas:
            rows = [r for r in rows if (r[7] or "NO").upper() == "SI"]

        for r in rows:
            atendido = (r[7] or "NO").upper() == "SI"
            # botón checkbox (toggle)
            chk = Button(text="☑" if atendido else "☐", size_hint_y=None, height=dp(28),
                         background_normal="", background_color=BG_CARD,
                         color=(SUCCESS if atendido else FG_SECONDARY),
                         font_size=dp(12), bold=True)
            chk.bind(on_release=lambda b, id_ser=r[0]: self._toggle_atendida(id_ser))
            self.tabla.add_widget(chk)
            for v in [r[1], r[2], r[3], r[4],
                      f"${float(r[5] or 0):.2f}" if self.ver_precios else "****"]:
                self.tabla.add_widget(Label(text=str(v), color=FG_PRIMARY,
                                            font_size=dp(9), size_hint_y=None,
                                            height=dp(28), shorten=True))

        atendidas = [r for r in rows if (r[7] or "NO").upper() == "SI"]
        if self.ver_precios:
            self.lbl_totales.text = f"Total: ${total:.2f}"
            self.lbl_resumen.text = (f"Atendidas: {len(atendidas)} | "
                                     f"Ingresos: ${sum(float(x[5] or 0) for x in atendidas):.2f}")
        else:
            self.lbl_totales.text = "Total: [OCULTO]"
            self.lbl_resumen.text = f"Atendidas: {len(atendidas)} | Ingresos: [OCULTO]"

    def _toggle_atendida(self, id_ser):
        conn = conectar_bd()
        cur = conn.cursor()
        cur.execute("SELECT atendido FROM servicios_agendados WHERE id_ser_agen=%s", (id_ser,))
        row = cur.fetchone()
        if not row:
            conn.close(); return
        nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
        cur.execute("UPDATE servicios_agendados SET atendido=%s WHERE id_ser_agen=%s",
                    (nuevo, id_ser))
        conn.commit()
        conn.close()
        self._cargar()


# ══════════════════════ APP PRINCIPAL ══════════════════════
class BAR_SAPApp(App):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.cliente_actual = None
        self.carrito = []
        self.alarmas = []
        self.alarmas_pendientes = None
        self.bg_image_path = None

    def build(self):
        Window.clearcolor = BG_MAIN
        self.title = "BAR SAP"
        self.sm = ScreenManager(transition=SlideTransition())
        self.sm.add_widget(InicioScreen(self))
        self.sm.add_widget(RegistroScreen(self))
        self.sm.add_widget(ReservasScreen(self))
        self.sm.add_widget(AlarmasScreen(self))
        self.sm.add_widget(GaleriaScreen(self))
        self.sm.add_widget(InformeScreen(self))
        # Polling de alarmas cada 20 s
        Clock.schedule_interval(self._poll_alarmas, 20)
        return self.sm

    def go(self, name):
        self.sm.current = name

    # ── Fondo ──
    def elegir_fondo(self):
        content = BoxLayout(orientation="vertical", spacing=dp(6))
        fc = FileChooserListView(path=os.path.expanduser("~"),
                                 filters=["*.png", "*.jpg", "*.jpeg", "*.webp"])
        content.add_widget(fc)
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))

        def _ok(*a):
            if fc.selection:
                self.bg_image_path = fc.selection[0]
                pop.dismiss()
                self.go("inicio")

        row.add_widget(Button(text="Elegir", background_normal="",
                              background_color=ACCENT, color=BG_MAIN,
                              bold=True, on_release=_ok))
        row.add_widget(Button(text="Cancelar", background_normal="",
                              background_color=BG_CARD, color=FG_PRIMARY,
                              on_release=lambda *a: pop.dismiss()))
        content.add_widget(row)
        pop = Popup(title="Elegir fondo", content=content,
                    size_hint=(0.95, 0.95), title_color=FG_PRIMARY,
                    background_color=BG_CARD, separator_color=ACCENT2)
        pop.open()

    # ── Alarmas ──
    def _poll_alarmas(self, dt):
        ahora = datetime.datetime.now()
        for a in self.alarmas:
            if not a["activa"] or a["disparada"]:
                continue
            try:
                fh = datetime.datetime.strptime(
                    f"{a['fecha_reserva']} {a['hora_reserva']}", "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            target = fh - datetime.timedelta(minutes=a["minutos_antes"])
            if ahora >= target:
                a["disparada"] = True
                self._disparar(a)

    def _disparar(self, a):
        msg = f"Tu cita es a las {a['hora_reserva']} el {a['fecha_reserva']}.\n(Faltan {a['minutos_antes']} min)"
        if HAS_PLYER:
            try:
                plyer_vib.vibrate(0.8)
                plyer_notif.notify(title="🔔 Recordatorio BAR SAP", message=msg)
            except Exception:
                pass
        show_info("🔔 Recordatorio", msg)


if __name__ == "__main__":
    BAR_SAPApp().run()
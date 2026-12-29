"""
App Móvil - BAR SAP (Barbería / Spa / Peluquería)
Cliente: Registro Emergente | Galería / Revista | Informe de Agenda
Estilo: Dark-Amber Glass Modernizado | Base de datos: Neon PostgreSQL (spa-bar)
"""

import base64
import datetime
import io
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import psycopg2

try:
    from PIL import Image, ImageEnhance, ImageOps, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


# ---------- Conexión Neon PostgreSQL (spa-bar) ----------
RAW_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://neondb_owner:npg_5aHTnMtDIE9L@ep-dark-silence-b6qgi4e0-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
)


def _normalizar_url_neon(url: str) -> str:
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


DATABASE_URL = _normalizar_url_neon(RAW_DATABASE_URL)

# ---------- Tema Dark-Amber Glass Modernizado ----------
BG_MAIN = "#070605"          # Fondo oscuro profundo
BG_SURFACE = "#0E0B09"       # Superficie elevada sutil
BG_CARD = "#16120E"          # Tarjetas / cabeceras vidrio oscuro cálido
BG_CARD_ALT = "#1E1813"      # Variante de tarjeta / fila alterna
BG_INPUT = "#241D16"         # Campos de entrada / listas
FG_PRIMARY = "#F8FAFC"       # Texto principal claro
FG_SECONDARY = "#C7B9A5"     # Texto secundario cálido / arena
FG_MUTED = "#948777"         # Texto sutil / placeholders
ACCENT = "#F59E0B"           # Ámbar principal
ACCENT_BRIGHT = "#FDE68A"    # Dorado / ámbar brillante
ACCENT2 = "#D97706"          # Ámbar intenso / bronce
SUCCESS = "#22C55E"          # Confirmación
WARN = "#FBBF24"             # Advertencia / recordatorio
DANGER = "#DC2626"           # Eliminar / alerta

TONOS_DISPONIBLES = ["Beep Corto", "Beep Doble", "Alarma Larga"]
TIEMPOS_ALARMA = [60, 30, 15]


def conectar_bd():
    return psycopg2.connect(DATABASE_URL, sslmode="require", connect_timeout=10)


# ==============================================================================
# OVERLAY / MODAL DE CARGA CON GIF ANIMADO Y MENSAJE "TRABAJANDO..."
# ==============================================================================
class CargandoOverlay:
    """Muestra un modal/overlay con GIF animado (si está disponible) o indicador
    visual y un mensaje claro de que la aplicación está trabajando."""

    def __init__(self, parent, mensaje="Trabajando... procesando información", gif_path=None):
        self.parent = parent
        self.mensaje = mensaje
        self.gif_path = gif_path
        self.frames = []
        self.frame_idx = 0
        self.after_id = None
        self.top = None
        self.lbl_gif = None
        self.lbl_msg = None

    def _cargar_frames_gif(self):
        self.frames = []
        if not HAS_PIL or not self.gif_path or not os.path.exists(self.gif_path):
            return
        try:
            im = Image.open(self.gif_path)
            n_frames = getattr(im, "n_frames", 1)
            for i in range(n_frames):
                im.seek(i)
                frame = im.convert("RGBA").resize((76, 76), Image.Resampling.LANCZOS)
                self.frames.append(ImageTk.PhotoImage(frame))
        except Exception:
            self.frames = []

    def mostrar(self, mensaje=None, gif_path=None):
        if mensaje:
            self.mensaje = mensaje
        if gif_path is not None:
            self.gif_path = gif_path

        self.ocultar()
        self._cargar_frames_gif()

        self.top = tk.Toplevel(self.parent)
        self.top.overrideredirect(True)
        self.top.configure(bg=ACCENT2)

        try:
            self.parent.update_idletasks()
            px = self.parent.winfo_rootx()
            py = self.parent.winfo_rooty()
            pw = self.parent.winfo_width() or 430
            ph = self.parent.winfo_height() or 830
            w, h = 320, 175
            x = px + (pw - w) // 2
            y = py + (ph - h) // 2
            self.top.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            self.top.geometry("320x175+60+250")

        try:
            self.top.attributes("-topmost", True)
        except Exception:
            pass

        outer = tk.Frame(self.top, bg=ACCENT2, padx=2, pady=2)
        outer.pack(fill="both", expand=True)

        box = tk.Frame(outer, bg=BG_CARD, padx=18, pady=16)
        box.pack(fill="both", expand=True)

        self.lbl_gif = tk.Label(box, bg=BG_CARD, fg=ACCENT_BRIGHT)
        self.lbl_gif.pack(pady=(2, 8))

        self.lbl_msg = tk.Label(
            box,
            text=self.mensaje,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 10, "bold"),
            wraplength=270,
            justify="center",
        )
        self.lbl_msg.pack()

        tk.Label(
            box,
            text="Por favor espera un momento...",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=("Segoe UI", 8, "italic"),
        ).pack(pady=(4, 0))

        if self.frames:
            self._animar_gif()
        else:
            self._animar_fallback()

    def _animar_gif(self):
        if not self.top or not self.top.winfo_exists() or not self.frames:
            return
        photo = self.frames[self.frame_idx % len(self.frames)]
        self.lbl_gif.config(image=photo, text="")
        self.lbl_gif.image = photo
        self.frame_idx += 1
        self.after_id = self.top.after(90, self._animar_gif)

    def _animar_fallback(self):
        if not self.top or not self.top.winfo_exists():
            return
        dots = ["◐  Trabajando", "◓  Trabajando.", "◑  Trabajando..", "◒  Trabajando..."]
        txt = dots[self.frame_idx % len(dots)]
        self.lbl_gif.config(
            text=txt,
            fg=ACCENT,
            font=("Segoe UI", 13, "bold"),
        )
        self.frame_idx += 1
        self.after_id = self.top.after(140, self._animar_fallback)

    def actualizar_mensaje(self, mensaje):
        self.mensaje = mensaje
        if self.lbl_msg and self.top and self.top.winfo_exists():
            self.lbl_msg.config(text=mensaje)

    def ocultar(self):
        if self.after_id and self.top:
            try:
                self.top.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None
        if self.top:
            try:
                self.top.destroy()
            except Exception:
                pass
            self.top = None
            self.lbl_gif = None
            self.lbl_msg = None


# ==============================================================================
# APP MÓVIL - DARK-AMBER GLASS MODERNIZADO + NEON
# ==============================================================================
class AppMovil(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("BAR SAP — Móvil Modernizado")
        self.geometry("430x830")
        self.configure(bg=BG_MAIN)
        self.resizable(False, False)

        self._configurar_estilos_ttk()

        # --- Estado global ---
        self.cliente_actual = None
        self.dict_clientes = {}
        self.dict_areas = {}
        self.dict_empleados = {}

        self.galeria_items = []
        self.indice_galeria = 0
        self.sub_indice_vista = 0
        self.timer_carrusel = None
        self.timer_alarmas = None
        self.alarmas = []
        self.vistas = []

        # Ruta de imagen de fondo y GIF de carga opcionales
        self.bg_image_path = self._buscar_recurso_por_defecto([
            "assets/alefdoor-bg-dark-amber.png",
            "alefdoor-bg-dark-amber.png",
        ])
        self.loading_gif_path = self._buscar_recurso_por_defecto([
            "assets/loading.gif",
            "loading.gif",
            "assets/cargando.gif",
            "cargando.gif",
        ])

        self.carrusel_pausado = False

        # Estado del informe de agenda
        self.orden_informe = "HORA"
        self.ver_solo_atendidas = False
        self.var_ver_precios = tk.BooleanVar(value=True)

        # Overlay de carga ("Trabajando..." / GIF)
        self.overlay_carga = CargandoOverlay(
            self,
            mensaje="Trabajando... cargando información",
            gif_path=self.loading_gif_path,
        )

        # --- Contenedor principal ---
        self.container = tk.Frame(self, bg=BG_MAIN)
        self.container.pack(fill="both", expand=True)

        self.mostrar_inicio()
        self._poll_alarmas()

    def _buscar_recurso_por_defecto(self, candidatas):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        for rel in candidatas:
            p = rel if os.path.isabs(rel) else os.path.join(base_dir, rel)
            if os.path.exists(p):
                return p
        return None

    def _ejecutar_con_carga(self, mensaje, tarea_fn, on_success=None, on_error=None):
        """Ejecuta tarea_fn en un hilo en segundo plano mostrando el overlay
        con mensaje de 'Trabajando...' / GIF animado y devuelve el resultado al hilo UI."""
        self.overlay_carga.mostrar(mensaje=mensaje, gif_path=self.loading_gif_path)

        def _worker():
            try:
                resultado = tarea_fn()
                self.after(0, lambda res=resultado: _done_ok(res))
            except Exception as exc:
                self.after(0, lambda err=exc: _done_err(err))

        def _done_ok(res):
            self.overlay_carga.ocultar()
            if on_success:
                on_success(res)

        def _done_err(err):
            self.overlay_carga.ocultar()
            if on_error:
                on_error(err)
            else:
                messagebox.showerror("Error", str(err))

        threading.Thread(target=_worker, daemon=True).start()

    def _configurar_estilos_ttk(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_CARD,
            foreground=FG_PRIMARY,
            arrowcolor=ACCENT,
            bordercolor=ACCENT2,
            lightcolor=ACCENT2,
            darkcolor=BG_CARD,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", FG_PRIMARY)],
            selectbackground=[("readonly", ACCENT)],
            selectforeground=[("readonly", "#070605")],
        )

        style.configure("TNotebook", background=BG_MAIN, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=BG_CARD,
            foreground=FG_SECONDARY,
            padding=[12, 6],
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", ACCENT)],
            foreground=[("selected", "#070605")],
        )

        style.configure(
            "TCheckbutton",
            background=BG_MAIN,
            foreground=FG_SECONDARY,
            font=("Segoe UI", 9),
        )
        style.map(
            "TCheckbutton",
            background=[("active", BG_MAIN)],
            foreground=[("active", ACCENT_BRIGHT)],
        )

        style.configure(
            "Treeview",
            background=BG_INPUT,
            fieldbackground=BG_INPUT,
            foreground=FG_PRIMARY,
            bordercolor=BG_CARD,
            rowheight=26,
            font=("Segoe UI", 8),
        )
        style.configure(
            "Treeview.Heading",
            background=BG_CARD,
            foreground=ACCENT_BRIGHT,
            relief="flat",
            font=("Segoe UI", 8, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", ACCENT2)],
            foreground=[("selected", "#FFFFFF")],
        )

    # ==================================================================
    # UTILIDADES GENERALES
    # ==================================================================
    def _limpiar(self):
        if self.timer_carrusel:
            try:
                self.after_cancel(self.timer_carrusel)
            except Exception:
                pass
            self.timer_carrusel = None
        for w in self.container.winfo_children():
            w.destroy()

    def _btn(self, parent, text, command, bg=ACCENT, fg="#070605",
             size=13, pady=10, padx=20):
        b = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            font=("Segoe UI", size, "bold"),
            relief="flat",
            cursor="hand2",
            activebackground=ACCENT_BRIGHT if bg == ACCENT else BG_CARD_ALT,
            activeforeground=fg,
            highlightthickness=1,
            highlightbackground=ACCENT2 if bg in (ACCENT, BG_CARD, ACCENT2) else bg,
        )
        b.pack(fill="x", padx=padx, pady=pady)
        return b

    def _header_moderno(
        self,
        parent,
        titulo,
        subtitulo="BAR SAP · Dark-Amber Glass",
        on_back=None,
        right_btn_text=None,
        on_right_btn=None,
    ):
        f = tk.Frame(
            parent,
            bg=BG_CARD,
            height=74,
            highlightthickness=1,
            highlightbackground=ACCENT2,
        )
        f.pack(fill="x")
        f.pack_propagate(False)

        inner = tk.Frame(f, bg=BG_CARD)
        inner.pack(fill="both", expand=True, padx=10)

        if on_back:
            tk.Button(
                inner,
                text="← Volver",
                command=on_back,
                bg=BG_INPUT,
                fg=ACCENT_BRIGHT,
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                cursor="hand2",
                padx=9,
                pady=5,
                highlightthickness=1,
                highlightbackground=ACCENT2,
            ).pack(side="left", pady=16)

        if right_btn_text and on_right_btn:
            tk.Button(
                inner,
                text=right_btn_text,
                command=on_right_btn,
                bg=ACCENT,
                fg="#070605",
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                cursor="hand2",
                padx=9,
                pady=5,
                activebackground=ACCENT_BRIGHT,
            ).pack(side="right", pady=16)

        titles = tk.Frame(inner, bg=BG_CARD)
        titles.pack(side="left", expand=True, pady=12)

        tk.Label(
            titles,
            text=titulo,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 14, "bold"),
        ).pack()
        tk.Label(
            titles,
            text=subtitulo,
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=("Segoe UI", 8),
        ).pack()

    # ==================================================================
    # FONDO PERSONALIZADO Y GIF DE CARGA
    # ==================================================================
    def _elegir_fondo(self):
        ruta = filedialog.askopenfilename(
            title="Elegir imagen de fondo",
            filetypes=[
                ("Archivos de Imagen", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if ruta:
            self.bg_image_path = ruta
            self.mostrar_inicio()

    def _elegir_gif_carga(self):
        ruta = filedialog.askopenfilename(
            title="Elegir GIF animado de carga",
            filetypes=[
                ("GIF animado", "*.gif"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if ruta:
            self.loading_gif_path = ruta
            self.overlay_carga.gif_path = ruta
            messagebox.showinfo(
                "GIF de carga configurado",
                f"Se usará:\n{os.path.basename(ruta)}",
            )

    def _set_screen_background(self, parent):
        if not self.bg_image_path or not os.path.exists(self.bg_image_path):
            return
        if not HAS_PIL:
            return
        try:
            img = Image.open(self.bg_image_path).convert("RGB")
            img = ImageOps.fit(img, (430, 830), method=Image.Resampling.LANCZOS)
            img = ImageEnhance.Brightness(img).enhance(0.26)
            photo = ImageTk.PhotoImage(img)

            lbl = tk.Label(parent, image=photo, bd=0)
            lbl.image = photo
            lbl.place(x=0, y=0, relwidth=1, relheight=1)
            lbl.lower()
        except Exception as e:
            print(f"[Fondo] Error al cargar imagen: {e}")

    # ==================================================================
    # PANTALLA 1: INICIO MODERNIZADO (SIN RESERVAS; REGISTRO EMERGENTE)
    # ==================================================================
    def mostrar_inicio(self):
        self._limpiar()
        root = tk.Frame(self.container, bg=BG_MAIN)
        root.pack(fill="both", expand=True)

        self._set_screen_background(root)

        # Barra superior compacta de estado
        top_bar = tk.Frame(root, bg=BG_SURFACE, height=42)
        top_bar.pack(fill="x")
        top_bar.pack_propagate(False)

        estado_txt = (
            f"● Cliente: {self.cliente_actual['nombre']}"
            if self.cliente_actual
            else "● Invitado · Sin sesión activa"
        )
        estado_fg = SUCCESS if self.cliente_actual else FG_SECONDARY
        tk.Label(
            top_bar,
            text=estado_txt,
            bg=BG_SURFACE,
            fg=estado_fg,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=14, pady=10)

        tk.Label(
            top_bar,
            text="NEON DB",
            bg=BG_SURFACE,
            fg=ACCENT,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right", padx=14, pady=10)

        # Tarjeta Hero principal
        hero = tk.Frame(
            root,
            bg=BG_CARD,
            padx=20,
            pady=22,
            highlightthickness=1,
            highlightbackground=ACCENT2,
        )
        hero.pack(fill="x", padx=20, pady=(26, 16))

        tk.Label(
            hero,
            text="✂  BAR SAP",
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 24, "bold"),
        ).pack()
        tk.Label(
            hero,
            text="BARBERÍA · SPA · PELUQUERÍA",
            bg=BG_CARD,
            fg=ACCENT,
            font=("Segoe UI", 9, "bold"),
        ).pack(pady=(4, 2))
        tk.Label(
            hero,
            text="Estilo Dark-Amber Glass · Agenda & Revista",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=("Segoe UI", 9, "italic"),
        ).pack()

        if self.cliente_actual:
            badge = tk.Frame(hero, bg=BG_INPUT, padx=12, pady=8)
            badge.pack(fill="x", pady=(14, 0))
            tk.Label(
                badge,
                text=f"👤 {self.cliente_actual['nombre']}   ·   📱 {self.cliente_actual['celular']}",
                bg=BG_INPUT,
                fg=ACCENT_BRIGHT,
                font=("Segoe UI", 9, "bold"),
            ).pack()

        # Acciones principales (Sin opción de Reservas; Registrarse en ventana emergente)
        f_btns = tk.Frame(root, bg=BG_MAIN)
        f_btns.pack(fill="x", pady=(6, 10))

        self._btn(
            f_btns,
            "📝  REGISTRARSE",
            lambda: self.abrir_ventana_registro(on_registered=self.mostrar_inicio),
            bg=ACCENT,
            fg="#070605",
            size=13,
            pady=11,
        )
        self._btn(
            f_btns,
            "📋  INFORME DE AGENDA",
            self.mostrar_informe_agenda,
            bg=ACCENT2,
            fg="#FFFFFF",
            size=13,
            pady=11,
        )
        self._btn(
            f_btns,
            "🖼  GALERÍA / REVISTA",
            self.mostrar_galeria,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            size=12,
            pady=11,
        )

        if self.alarmas:
            activas = sum(1 for a in self.alarmas if a["activa"] and not a["disparada"])
            if activas:
                tk.Label(
                    f_btns,
                    text=f"🔔  {activas} recordatorio(s) activo(s)",
                    bg=BG_MAIN,
                    fg=WARN,
                    font=("Segoe UI", 9, "italic"),
                ).pack(pady=(6, 0))

        # Ajustes rápidos de apariencia (fondo y GIF de carga)
        f_cfg = tk.Frame(root, bg=BG_MAIN)
        f_cfg.pack(fill="x", padx=20, pady=(12, 18))

        texto_fondo = (
            "🖼 Fondo personalizado"
            if not self.bg_image_path
            else "🖼 Fondo: " + os.path.basename(self.bg_image_path)[:18]
        )
        tk.Button(
            f_cfg,
            text=texto_fondo,
            command=self._elegir_fondo,
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=("Segoe UI", 9),
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            cursor="hand2",
            pady=7,
        ).pack(side="left", expand=True, fill="x", padx=(0, 5))

        texto_gif = (
            "⏳ GIF carga"
            if not self.loading_gif_path
            else "⏳ GIF: " + os.path.basename(self.loading_gif_path)[:14]
        )
        tk.Button(
            f_cfg,
            text=texto_gif,
            command=self._elegir_gif_carga,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 9),
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            cursor="hand2",
            pady=7,
        ).pack(side="left", expand=True, fill="x", padx=(5, 0))

    # ==================================================================
    # VENTANA EMERGENTE (MODAL): REGISTRARSE
    # ==================================================================
    def abrir_ventana_registro(self, parent_win=None, on_registered=None):
        owner = parent_win if parent_win is not None else self
        win = tk.Toplevel(owner)
        win.title("Registrarse — BAR SAP")
        win.geometry("390x520")
        win.configure(bg=BG_MAIN)
        win.resizable(False, False)
        win.transient(owner)
        win.grab_set()

        try:
            owner.update_idletasks()
            px, py = owner.winfo_rootx(), owner.winfo_rooty()
            pw, ph = owner.winfo_width() or 430, owner.winfo_height() or 830
            win.geometry(f"390x520+{px + (pw - 390)//2}+{py + (ph - 520)//2}")
        except Exception:
            pass

        self._header_moderno(
            win,
            "📝 Registro de Cliente",
            "Ventana emergente · Neon PostgreSQL",
            on_back=win.destroy,
        )

        form = tk.Frame(win, bg=BG_MAIN, padx=22, pady=16)
        form.pack(fill="both", expand=True)

        def _campo(label_txt, focus=False):
            tk.Label(
                form,
                text=label_txt,
                bg=BG_MAIN,
                fg=FG_SECONDARY,
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w", pady=(0, 4))
            ent = tk.Entry(
                form,
                bg=BG_INPUT,
                fg=FG_PRIMARY,
                insertbackground=ACCENT,
                relief="flat",
                highlightthickness=1,
                highlightbackground=ACCENT2,
                font=("Segoe UI", 11),
            )
            ent.pack(fill="x", ipady=8, pady=(0, 14))
            if focus:
                ent.focus_set()
            return ent

        ent_celular = _campo("Número de celular *", focus=True)
        ent_alias = _campo("Alias (opcional)")
        ent_nombre = _campo("Nombre y Apellido *")
        ent_cumple = _campo("Día de Cumpleaños (ej: 15 de Mayo)")

        def _guardar():
            celular = ent_celular.get().strip()
            alias = ent_alias.get().strip()
            nombre = ent_nombre.get().strip()
            cumple = ent_cumple.get().strip()

            if not celular:
                messagebox.showwarning("Falta información", "Debes ingresar tu número de celular.", parent=win)
                return
            if not nombre:
                messagebox.showwarning("Falta información", "Debes ingresar tu nombre y apellido.", parent=win)
                return

            nombre_final = f"{nombre} ({alias})" if alias else nombre

            def _db_insert():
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
                    return id_cli
                finally:
                    conn.close()

            def _ok(id_cli):
                self.cliente_actual = {
                    "id": id_cli,
                    "celular": celular,
                    "nombre": nombre_final,
                }
                messagebox.showinfo(
                    "¡Cuenta creada!",
                    f"Bienvenido a BAR SAP:\n{nombre_final}\nCelular: {celular}",
                    parent=win,
                )
                win.destroy()
                if on_registered:
                    on_registered()

            def _err(exc):
                if isinstance(exc, psycopg2.IntegrityError):
                    messagebox.showerror(
                        "Número ya registrado",
                        "Ese número de celular ya está registrado.\nPrueba con otro.",
                        parent=win,
                    )
                else:
                    messagebox.showerror("Error al registrar", str(exc), parent=win)

            self._ejecutar_con_carga(
                "Trabajando... guardando tu registro",
                _db_insert,
                on_success=_ok,
                on_error=_err,
            )

        tk.Button(
            form,
            text="✅  CREAR CUENTA",
            command=_guardar,
            bg=ACCENT,
            fg="#070605",
            font=("Segoe UI", 12, "bold"),
            relief="flat",
            cursor="hand2",
            pady=10,
        ).pack(fill="x", pady=(6, 8))

        tk.Button(
            form,
            text="Cancelar",
            command=win.destroy,
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=("Segoe UI", 10),
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            cursor="hand2",
            pady=7,
        ).pack(fill="x")

    # ==================================================================
    # PANTALLA 2: GALERÍA / REVISTA CON CARGA ASÍNCRONA ("TRABAJANDO...")
    # ==================================================================
    def mostrar_galeria(self):
        self._limpiar()
        root = tk.Frame(self.container, bg=BG_MAIN)
        root.pack(fill="both", expand=True)

        self._header_moderno(
            root,
            "🖼 Galería / Revista",
            "Toca la imagen para pausar o reanudar",
            on_back=self.mostrar_inicio,
        )

        f_top = tk.Frame(root, bg=BG_MAIN)
        f_top.pack(fill="x", padx=15, pady=(10, 6))

        tk.Label(
            f_top,
            text="Servicio:",
            bg=BG_MAIN,
            fg=FG_SECONDARY,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        self.cb_gal_serv = ttk.Combobox(f_top, state="readonly", width=23)
        self.cb_gal_serv.pack(side="left", padx=8)

        tk.Button(
            f_top,
            text="🔍 Buscar",
            command=self._cargar_galeria,
            bg=ACCENT,
            fg="#070605",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=8,
            pady=3,
            cursor="hand2",
            activebackground=ACCENT_BRIGHT,
        ).pack(side="left")

        self.f_cine = tk.Frame(
            root,
            bg=BG_CARD,
            highlightthickness=1,
            highlightbackground=ACCENT2,
        )
        self.f_cine.pack(fill="both", expand=True, padx=15, pady=(4, 8))

        self.lbl_foto = tk.Label(
            self.f_cine,
            bg=BG_CARD,
            text="[ Trabajando... cargando servicios y galería ]",
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 10, "bold"),
            anchor="center",
        )
        self.lbl_foto.pack(fill="both", expand=True)

        self.lbl_foto.bind("<Button-1>", lambda e: self._toggle_pausa_carrusel())
        self.f_cine.bind("<Button-1>", lambda e: self._toggle_pausa_carrusel())

        self.lbl_tag = tk.Label(
            root, text="", bg=BG_MAIN, fg=ACCENT_BRIGHT, font=("Segoe UI", 11, "bold")
        )
        self.lbl_tag.pack(fill="x")

        self.lbl_estado_carrusel = tk.Label(
            root, text="", bg=BG_MAIN, fg=ACCENT, font=("Segoe UI", 9, "italic")
        )
        self.lbl_estado_carrusel.pack(fill="x", pady=(0, 6))

        self.lbl_info_titulo = tk.Label(
            root,
            text="",
            bg=BG_MAIN,
            fg=FG_PRIMARY,
            font=("Segoe UI", 11, "bold"),
            wraplength=400,
            justify="center",
        )
        self.lbl_info_titulo.pack(fill="x", padx=20, pady=(2, 0))

        self.lbl_info = tk.Label(
            root,
            text="",
            bg=BG_MAIN,
            fg=FG_SECONDARY,
            font=("Segoe UI", 9),
            wraplength=400,
            justify="center",
        )
        self.lbl_info.pack(fill="x", padx=20, pady=(0, 6))

        f_nav = tk.Frame(root, bg=BG_MAIN)
        f_nav.pack(fill="x", pady=(4, 15))

        self.btn_prev = tk.Button(
            f_nav,
            text="◀",
            command=self._gal_prev,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 14, "bold"),
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            width=4,
            cursor="hand2",
            activebackground=ACCENT,
            activeforeground="#070605",
        )
        self.btn_prev.pack(side="left", padx=15)

        self.lbl_contador = tk.Label(
            f_nav, text="0/0", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 11, "bold")
        )
        self.lbl_contador.pack(side="left", expand=True)

        self.btn_next = tk.Button(
            f_nav,
            text="▶",
            command=self._gal_next,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 14, "bold"),
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            width=4,
            cursor="hand2",
            activebackground=ACCENT,
            activeforeground="#070605",
        )
        self.btn_next.pack(side="right", padx=15)

        self._inicializar_galeria_async()

    def _inicializar_galeria_async(self):
        def _query():
            conn = conectar_bd()
            try:
                cur = conn.cursor()
                cur.execute("SELECT id_servicio, nom_servicio, estilo FROM servicio ORDER BY nom_servicio ASC")
                servicios = cur.fetchall()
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
                items = cur.fetchall()
                return servicios, items
            finally:
                conn.close()

        def _on_ok(data):
            servicios, items = data
            self.dict_gal_serv = {f"{r[1]} [{r[2] or 'Estándar'}]": r[0] for r in servicios}
            self.cb_gal_serv["values"] = ["-- Ver Todos --"] + list(self.dict_gal_serv.keys())
            self.cb_gal_serv.current(0)

            self.carrusel_pausado = False
            self._actualizar_estado_carrusel()
            self.galeria_items = items
            self._aplicar_items_galeria()

        self._ejecutar_con_carga(
            "Trabajando... cargando galería y servicios",
            _query,
            on_success=_on_ok,
        )

    def _cargar_galeria(self):
        self.carrusel_pausado = False
        self._actualizar_estado_carrusel()
        sel = self.cb_gal_serv.get()

        def _query():
            conn = conectar_bd()
            try:
                cur = conn.cursor()
                if sel == "-- Ver Todos --" or not sel:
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
                else:
                    id_serv = self.dict_gal_serv.get(sel)
                    cur.execute(
                        """
                        SELECT s.nom_servicio, s.estilo, g.doc_frente, g.doc_lado,
                               g.doc_atras, g.descripcion, g.fecha
                        FROM galeria g
                        JOIN servicio s ON g.id_servicio = s.id_servicio
                        WHERE g.id_servicio = %s AND UPPER(COALESCE(g.activo, 'SI')) = 'SI'
                        ORDER BY g.id_galeria DESC
                        """,
                        (id_serv,),
                    )
                return cur.fetchall()
            finally:
                conn.close()

        def _on_ok(items):
            self.galeria_items = items
            self._aplicar_items_galeria()

        self._ejecutar_con_carga(
            "Trabajando... consultando galería",
            _query,
            on_success=_on_ok,
        )

    def _aplicar_items_galeria(self):
        if not self.galeria_items:
            self.lbl_foto.config(image="", text="[ Sin registros disponibles ]")
            self.lbl_tag.config(text="")
            self.lbl_info_titulo.config(text="")
            self.lbl_info.config(text="")
            self.lbl_contador.config(text="0/0")
            self.lbl_estado_carrusel.config(text="")
            return

        self.indice_galeria = 0
        self._mostrar_gal_item()

    def _mostrar_gal_item(self):
        if not self.galeria_items:
            return
        item = self.galeria_items[self.indice_galeria]

        self.lbl_info_titulo.config(text=item[0])
        estilo = item[1] or "—"
        desc = item[5] or "—"
        fecha = item[6] or "—"
        self.lbl_info.config(text=f"Estilo: {estilo}   |   Fecha: {fecha}\n{desc}")
        self.lbl_contador.config(text=f"{self.indice_galeria + 1}/{len(self.galeria_items)}")

        self.vistas = [
            (item[2], "1. FRENTE"),
            (item[3], "2. LADO / PERFIL"),
            (item[4], "3. ATRÁS / POSTERIOR"),
        ]
        self.sub_indice_vista = 0

        if self.timer_carrusel:
            try:
                self.after_cancel(self.timer_carrusel)
            except Exception:
                pass
            self.timer_carrusel = None

        self._renderizar_vista_actual()
        self._programar_siguiente_frame()

    def _animar_carrusel(self):
        if self.carrusel_pausado or not getattr(self, "vistas", None):
            return
        self.sub_indice_vista = (self.sub_indice_vista + 1) % len(self.vistas)
        self._renderizar_vista_actual()
        self._programar_siguiente_frame()

    def _renderizar_vista_actual(self):
        if not getattr(self, "vistas", None):
            return
        ruta, tag = self.vistas[self.sub_indice_vista]
        self.lbl_tag.config(text=f"— {tag} —")
        self._render_cine(ruta)

    def _programar_siguiente_frame(self):
        if self.timer_carrusel:
            try:
                self.after_cancel(self.timer_carrusel)
            except Exception:
                pass
            self.timer_carrusel = None

        if self.carrusel_pausado or not getattr(self, "vistas", None):
            return

        self.timer_carrusel = self.after(3000, self._animar_carrusel)

    def _toggle_pausa_carrusel(self):
        if not getattr(self, "galeria_items", None):
            return
        self.carrusel_pausado = not self.carrusel_pausado
        self._actualizar_estado_carrusel()

        if self.carrusel_pausado:
            if self.timer_carrusel:
                try:
                    self.after_cancel(self.timer_carrusel)
                except Exception:
                    pass
                self.timer_carrusel = None
        else:
            self._renderizar_vista_actual()
            self._programar_siguiente_frame()

    def _actualizar_estado_carrusel(self):
        if not hasattr(self, "lbl_estado_carrusel"):
            return
        if self.carrusel_pausado:
            self.lbl_estado_carrusel.config(
                text="⏸  PAUSADO  —  toca la foto para reanudar", fg=WARN
            )
        else:
            self.lbl_estado_carrusel.config(
                text="▶  REPRODUCIENDO  —  toca la foto para pausar", fg=ACCENT
            )

    def _resolver_ruta_imagen(self, ruta):
        if not ruta:
            return None
        limpia = str(ruta).strip()
        if not limpia or limpia.lower().startswith("data:image"):
            return None
        if os.path.isabs(limpia) and os.path.exists(limpia):
            return limpia

        base_dir = os.path.dirname(os.path.abspath(__file__))
        candidatas = [
            limpia,
            os.path.join(base_dir, limpia),
            os.path.join(base_dir, "galeria", os.path.basename(limpia)),
            os.path.join(base_dir, "static", "galeria", os.path.basename(limpia)),
            os.path.join(base_dir, "imagenes", os.path.basename(limpia)),
        ]
        for cand in candidatas:
            if os.path.exists(cand):
                return cand
        return None

    def _cargar_imagen_pil(self, valor):
        if not valor or not HAS_PIL:
            return None
        texto = str(valor).strip()
        if not texto:
            return None

        b64_data = None
        if texto.lower().startswith("data:image") and "," in texto:
            b64_data = texto.split(",", 1)[1].strip()
        elif len(texto) > 120 and not os.path.exists(texto):
            b64_data = texto

        if b64_data:
            try:
                raw = base64.b64decode(b64_data, validate=False)
                return Image.open(io.BytesIO(raw)).convert("RGB")
            except Exception:
                pass

        ruta_valida = self._resolver_ruta_imagen(texto)
        if ruta_valida:
            try:
                return Image.open(ruta_valida).convert("RGB")
            except Exception:
                return None
        return None

    def _render_cine(self, ruta):
        if not HAS_PIL:
            self.lbl_foto.config(
                image="",
                text=f"[ Instala Pillow: {os.path.basename(str(ruta or ''))} ]",
            )
            return
        try:
            img = self._cargar_imagen_pil(ruta)
            if img is None:
                self.lbl_foto.config(image="", text="[ Sin Toma ]")
                return
            img = ImageOps.fit(img, (340, 340), method=Image.Resampling.LANCZOS)
            tkimg = ImageTk.PhotoImage(img)
            self.lbl_foto.image = tkimg
            self.lbl_foto.config(image=tkimg, text="")
        except Exception as e:
            self.lbl_foto.config(image="", text=f"[ Error: {e} ]")

    def _gal_prev(self):
        if not self.galeria_items:
            return
        self.indice_galeria = (self.indice_galeria - 1) % len(self.galeria_items)
        self._mostrar_gal_item()

    def _gal_next(self):
        if not self.galeria_items:
            return
        self.indice_galeria = (self.indice_galeria + 1) % len(self.galeria_items)
        self._mostrar_gal_item()

    # ==================================================================
    # PANTALLA 3: INFORME DE AGENDA MODERNIZADO (CON CARGA ASÍNCRONA)
    # ==================================================================
    def mostrar_informe_agenda(self):
        self._limpiar()
        root = tk.Frame(self.container, bg=BG_MAIN)
        root.pack(fill="both", expand=True)

        self._header_moderno(
            root,
            "📋 Informe de Agenda",
            "Clic en ☑/☐ atendida · Doble clic edita/agenda",
            on_back=self.mostrar_inicio,
            right_btn_text="📝 Registrar",
            on_right_btn=lambda: self.abrir_ventana_registro(parent_win=self),
        )

        # Barra de filtros modernizada
        filtros = tk.Frame(
            root,
            bg=BG_SURFACE,
            padx=8,
            pady=8,
            highlightthickness=1,
            highlightbackground=ACCENT2,
        )
        filtros.pack(fill="x", padx=8, pady=(8, 4))

        tk.Label(
            filtros, text="Fecha:", bg=BG_SURFACE, fg=FG_SECONDARY, font=("Segoe UI", 9, "bold")
        ).grid(row=0, column=0, sticky="e", padx=2)

        self.cb_inf_fecha = ttk.Combobox(filtros, width=11, state="readonly")
        hoy = datetime.date.today()
        self.cb_inf_fecha["values"] = [
            (hoy + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(5)
        ]
        self.cb_inf_fecha.current(0)
        self.cb_inf_fecha.grid(row=0, column=1, padx=3)
        self.cb_inf_fecha.bind("<<ComboboxSelected>>", lambda e: self._cargar_informe_agenda())

        ttk.Checkbutton(
            filtros,
            text="Precios",
            variable=self.var_ver_precios,
            command=self._cargar_informe_agenda,
        ).grid(row=0, column=2, padx=3)

        self.btn_orden_inf = tk.Button(
            filtros,
            text="🔀 HORA" if self.orden_informe == "HORA" else "🔀 EMPLEADO",
            command=self._toggle_orden_informe,
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            font=("Segoe UI", 8, "bold"),
            padx=5,
            pady=2,
            cursor="hand2",
        )
        self.btn_orden_inf.grid(row=0, column=3, padx=2)

        self.btn_atend_inf = tk.Button(
            filtros,
            text="👁 TODAS" if not self.ver_solo_atendidas else "👁 ATENDIDAS",
            command=self._toggle_ver_atendidas,
            bg=BG_CARD,
            fg=WARN,
            relief="flat",
            highlightthickness=1,
            highlightbackground=ACCENT2,
            font=("Segoe UI", 8, "bold"),
            padx=5,
            pady=2,
            cursor="hand2",
        )
        self.btn_atend_inf.grid(row=0, column=4, padx=2)

        tk.Button(
            filtros,
            text="🔄",
            command=self._cargar_informe_agenda,
            bg=ACCENT,
            fg="#070605",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=6,
            pady=2,
            cursor="hand2",
        ).grid(row=0, column=5, padx=2)

        f_tree = tk.Frame(root, bg=BG_MAIN)
        f_tree.pack(fill="both", expand=True, padx=6, pady=4)

        self.tree_informe = ttk.Treeview(
            f_tree,
            columns=("Atend", "Hora", "Estado", "Servicio", "Empleado", "Cliente", "Precio"),
            show="headings",
            height=18,
        )

        self.tree_informe.tag_configure("res_par", background="#3B2808", foreground="#FDE68A")
        self.tree_informe.tag_configure("res_impar", background="#4D340B", foreground="#FEF3C7")
        self.tree_informe.tag_configure("aten_par", background="#143622", foreground="#86EFAC")
        self.tree_informe.tag_configure("aten_impar", background="#1B462D", foreground="#BBF7D0")
        self.tree_informe.tag_configure("libre_par", background=BG_CARD, foreground=FG_SECONDARY)
        self.tree_informe.tag_configure("libre_impar", background=BG_CARD_ALT, foreground="#D6C7B2")
        self.tree_informe.tag_configure(
            "emp_header", background="#2A1F12", foreground=ACCENT_BRIGHT, font=("Segoe UI", 9, "bold")
        )
        self.tree_informe.tag_configure(
            "agendar_otra", background="#261D12", foreground=ACCENT, font=("Segoe UI", 8, "italic")
        )

        vsb = ttk.Scrollbar(f_tree, orient="vertical", command=self.tree_informe.yview)
        hsb = ttk.Scrollbar(f_tree, orient="horizontal", command=self.tree_informe.xview)
        self.tree_informe.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_informe.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        f_tree.grid_rowconfigure(0, weight=1)
        f_tree.grid_columnconfigure(0, weight=1)

        for col, txt, w in [
            ("Atend", "Atend", 38),
            ("Hora", "Hora", 45),
            ("Estado", "Estado", 95),
            ("Servicio", "Servicio", 110),
            ("Empleado", "Empleado", 95),
            ("Cliente", "Cliente", 95),
            ("Precio", "Precio", 60),
        ]:
            self.tree_informe.heading(col, text=txt)
            self.tree_informe.column(col, width=w, anchor="center")

        self.tree_informe.bind("<Button-1>", self.on_tree_click_checkbox)
        self.tree_informe.bind("<Double-Button-1>", self.abrir_modificacion_cita)

        # Panel inferior de totales
        resumen_box = tk.Frame(
            root,
            bg=BG_CARD,
            padx=12,
            pady=8,
            highlightthickness=1,
            highlightbackground=ACCENT2,
        )
        resumen_box.pack(fill="x", padx=8, pady=(2, 10))

        self.lbl_total_informe = tk.Label(
            resumen_box,
            text="Trabajando... calculando totales",
            bg=BG_CARD,
            fg=ACCENT_BRIGHT,
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_total_informe.pack(fill="x")

        self.lbl_resumen_atendidas = tk.Label(
            resumen_box,
            text="",
            bg=BG_CARD,
            fg=WARN,
            font=("Segoe UI", 9, "italic"),
        )
        self.lbl_resumen_atendidas.pack(fill="x")

        self._cargar_informe_agenda()

    def _cargar_informe_agenda(self):
        fecha = self.cb_inf_fecha.get().strip()
        if not fecha:
            return

        solo_atendidas = self.ver_solo_atendidas
        ver_precios = self.var_ver_precios.get()
        orden = self.orden_informe

        def _query():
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
                rows = cur.fetchall()

                cur.execute(
                    """
                    SELECT SUM(sa.precio) FROM servicios_agendados sa
                    JOIN agenda a ON sa.id_agenda = a.id_agenda
                    WHERE a.fecha_reserva = %s
                    """,
                    (fecha,),
                )
                total_suma = float(cur.fetchone()[0] or 0.0)
                return rows, total_suma
            finally:
                conn.close()

        def _on_ok(data):
            rows, total_suma = data
            for i in self.tree_informe.get_children():
                self.tree_informe.delete(i)

            if solo_atendidas:
                rows = [r for r in rows if (r[7] or "NO").upper() == "SI"]

            if orden == "HORA":
                self._render_informe_por_hora(rows, ver_precios)
            else:
                self._render_informe_por_empleado(rows, ver_precios)

            atendidas_citas = [r for r in rows if (r[7] or "NO").upper() == "SI"]
            cant_atendidas = len(atendidas_citas)
            suma_atendidas = sum(float(r[5] or 0.0) for r in atendidas_citas)

            if ver_precios:
                self.lbl_total_informe.config(text=f"Sumatoria Total de Precios: ${total_suma:.2f}")
                self.lbl_resumen_atendidas.config(
                    text=f"Resumen Atendidas: {cant_atendidas} cita(s) | "
                         f"Ingresos por atendidas: ${suma_atendidas:.2f}"
                )
            else:
                self.lbl_total_informe.config(text="Sumatoria Total de Precios: [OCULTO]")
                self.lbl_resumen_atendidas.config(
                    text=f"Resumen Atendidas: {cant_atendidas} cita(s) | "
                         f"Ingresos por atendidas: [OCULTO]"
                )

        self._ejecutar_con_carga(
            f"Trabajando... cargando agenda ({fecha})",
            _query,
            on_success=_on_ok,
        )

    def _render_informe_por_hora(self, rows, ver_precios):
        citas_hora = {}
        for r in rows:
            citas_hora.setdefault(r[1], []).append(r)

        horas = [f"{h:02d}:00" for h in range(8, 21)]
        rc, lc = 0, 0
        for hora in horas:
            citas = citas_hora.get(hora, [])
            if citas:
                for idx, r in enumerate(citas):
                    atendido = (r[7] or "NO").upper() == "SI"
                    tag = (
                        ("aten_par" if rc % 2 == 0 else "aten_impar")
                        if atendido
                        else ("res_par" if rc % 2 == 0 else "res_impar")
                    )
                    rc += 1
                    precio_txt = f"${float(r[5] or 0):.2f}" if ver_precios else "******"
                    hora_txt = hora if idx == 0 else ""
                    self.tree_informe.insert(
                        "",
                        "end",
                        iid=f"cita_{r[0]}",
                        values=(
                            "☑" if atendido else "☐",
                            hora_txt,
                            "RESERVADO",
                            r[2],
                            r[3],
                            r[4],
                            precio_txt,
                        ),
                        tags=(tag,),
                    )

                self.tree_informe.insert(
                    "",
                    "end",
                    iid=f"libre_{hora}",
                    values=(
                        "",
                        "",
                        "↳ [ AGENDAR OTRA ]",
                        "-----",
                        "-----",
                        "-----",
                        "$0.00" if ver_precios else "******",
                    ),
                    tags=("agendar_otra",),
                )
            else:
                tag = "libre_par" if lc % 2 == 0 else "libre_impar"
                lc += 1
                self.tree_informe.insert(
                    "",
                    "end",
                    iid=f"libre_{hora}",
                    values=(
                        "",
                        hora,
                        "[ DISPONIBLE ]",
                        "-----",
                        "-----",
                        "-----",
                        "$0.00" if ver_precios else "******",
                    ),
                    tags=(tag,),
                )

    def _render_informe_por_empleado(self, rows, ver_precios):
        if not rows:
            self.tree_informe.insert(
                "",
                "end",
                iid="sin_citas",
                values=("--", "--", "SIN CITAS PARA ESTA FECHA", "--", "--", "--", "--"),
                tags=("libre_par",),
            )
            return

        por_emp = {}
        for r in rows:
            por_emp.setdefault(r[3], []).append(r)

        for i, emp in enumerate(sorted(por_emp.keys())):
            citas = sorted(por_emp[emp], key=lambda x: x[1])
            aten = sum(1 for c in citas if (c[7] or "NO").upper() == "SI")
            self.tree_informe.insert(
                "",
                "end",
                iid=f"emp_hdr_{i}",
                values=(f"👤 {emp} - {len(citas)} cita(s) - {aten} atendida(s)", "", "", "", "", "", ""),
                tags=("emp_header",),
            )
            for idx, r in enumerate(citas):
                atendido = (r[7] or "NO").upper() == "SI"
                tag = (
                    ("aten_par" if idx % 2 == 0 else "aten_impar")
                    if atendido
                    else ("res_par" if idx % 2 == 0 else "res_impar")
                )
                precio_txt = f"${float(r[5] or 0):.2f}" if ver_precios else "******"
                self.tree_informe.insert(
                    "",
                    "end",
                    iid=f"cita_{r[0]}",
                    values=(
                        "☑" if atendido else "☐",
                        r[1],
                        "RESERVADO",
                        r[2],
                        r[3],
                        r[4],
                        precio_txt,
                    ),
                    tags=(tag,),
                )

    def _toggle_orden_informe(self):
        self.orden_informe = "EMPLEADO" if self.orden_informe == "HORA" else "HORA"
        self.btn_orden_inf.config(
            text="🔀 HORA" if self.orden_informe == "HORA" else "🔀 EMPLEADO"
        )
        self._cargar_informe_agenda()

    def _toggle_ver_atendidas(self):
        self.ver_solo_atendidas = not self.ver_solo_atendidas
        self.btn_atend_inf.config(
            text="👁 TODAS" if not self.ver_solo_atendidas else "👁 ATENDIDAS"
        )
        self._cargar_informe_agenda()

    def on_tree_click_checkbox(self, event):
        col = self.tree_informe.identify_column(event.x)
        iid = self.tree_informe.identify_row(event.y)
        if not iid:
            return

        if col == "#1" and iid.startswith("cita_"):
            try:
                id_ser = int(iid.split("_", 1)[1])
            except Exception:
                return
            self.toggle_atendida(id_ser)

    def toggle_atendida(self, id_ser_agen):
        def _db_toggle():
            conn = conectar_bd()
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT atendido FROM servicios_agendados WHERE id_ser_agen = %s",
                    (id_ser_agen,),
                )
                row = cur.fetchone()
                if not row:
                    return False
                nuevo = "SI" if (row[0] or "NO").upper() != "SI" else "NO"
                cur.execute(
                    "UPDATE servicios_agendados SET atendido = %s WHERE id_ser_agen = %s",
                    (nuevo, id_ser_agen),
                )
                conn.commit()
                return True
            finally:
                conn.close()

        def _done(ok):
            if ok:
                self._cargar_informe_agenda()

        self._ejecutar_con_carga(
            "Trabajando... actualizando estado",
            _db_toggle,
            on_success=_done,
        )

    def abrir_modificacion_cita(self, event):
        iid = self.tree_informe.identify_row(event.y)
        if not iid:
            return

        if iid.startswith("cita_"):
            try:
                id_ser = int(iid.split("_", 1)[1])
            except Exception:
                return
            self._mostrar_ventana_modificar_cita(id_ser)
        elif iid.startswith("libre_"):
            hora = iid.split("_", 1)[1]
            fecha = self.cb_inf_fecha.get().strip()
            if fecha:
                self._mostrar_ventana_agendar_desde_informe(fecha, hora)

    def _empleado_ocupado(self, id_emp, fecha, hora, cursor=None):
        cerrar = False
        if cursor is None:
            conn = conectar_bd()
            cursor = conn.cursor()
            cerrar = True
        cursor.execute(
            """
            SELECT COUNT(*) FROM servicios_agendados sa
            JOIN agenda a ON sa.id_agenda = a.id_agenda
            WHERE sa.id_empleado = %s AND a.fecha_reserva = %s AND sa.hora = %s
            """,
            (id_emp, fecha, hora),
        )
        ocupado = cursor.fetchone()[0] > 0
        if cerrar:
            cursor.close()
            conn.close()
        return ocupado

    def _mostrar_ventana_modificar_cita(self, id_ser_agen):
        def _cargar_datos():
            conn = conectar_bd()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT sa.id_agenda, sa.id_servicio, sa.id_empleado, sa.hora, sa.precio,
                           a.fecha_reserva, a.id_cliente, a.propina,
                           s.nom_servicio, s.estilo,
                           e.nombres || ' ' || e.apellidos, e.cedula,
                           c.nombre_apellido, c.nro_celular, sa.atendido
                    FROM servicios_agendados sa
                    JOIN agenda a ON sa.id_agenda = a.id_agenda
                    JOIN servicio s ON sa.id_servicio = s.id_servicio
                    JOIN empleado e ON sa.id_empleado = e.id_empleado
                    JOIN cliente c ON a.id_cliente = c.id_cliente
                    WHERE sa.id_ser_agen = %s
                    """,
                    (id_ser_agen,),
                )
                row = cur.fetchone()
                cur.execute(
                    "SELECT id_servicio, nom_servicio, estilo, precio "
                    "FROM servicio ORDER BY nom_servicio ASC"
                )
                servicios = cur.fetchall()
                return row, servicios
            finally:
                conn.close()

        def _abrir(data):
            row, servicios = data
            if not row:
                messagebox.showerror("Error", "Cita no encontrada.")
                return

            (
                id_agenda,
                id_serv_act,
                id_emp_act,
                hora_act,
                precio_act,
                fecha_res,
                id_cli,
                propina,
                nom_serv,
                estilo,
                nom_emp_act,
                ced_emp,
                nom_cli,
                cel_cli,
                atendido_act,
            ) = row

            dict_serv = {
                f"{s[1]} [{s[2] or 'Estándar'}] - ${float(s[3] or 0):.2f}": (s[0], float(s[3] or 0))
                for s in servicios
            }

            win = tk.Toplevel(self)
            win.title("Modificar Cita — BAR SAP")
            win.geometry("400x640")
            win.configure(bg=BG_MAIN)
            win.transient(self)
            win.grab_set()

            tk.Label(
                win,
                text=f"👤 {nom_cli}",
                bg=BG_MAIN,
                fg=ACCENT_BRIGHT,
                font=("Segoe UI", 12, "bold"),
            ).pack(pady=(15, 2))
            tk.Label(
                win,
                text=f"📱 {cel_cli}",
                bg=BG_MAIN,
                fg=FG_SECONDARY,
                font=("Segoe UI", 10),
            ).pack()

            frm = tk.Frame(win, bg=BG_MAIN)
            frm.pack(fill="both", expand=True, padx=20, pady=10)

            tk.Label(
                frm, text="Fecha (AAAA-MM-DD):", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 9)
            ).pack(anchor="w")
            cb_fecha = ttk.Combobox(frm, width=25)
            hoy = datetime.date.today()
            cb_fecha["values"] = [
                (hoy + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(30)
            ]
            cb_fecha.set(fecha_res)
            cb_fecha.pack(fill="x", pady=(0, 8))

            tk.Label(
                frm, text="Hora (HH:MM):", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 9)
            ).pack(anchor="w")
            ent_hora = ttk.Entry(frm, width=25)
            ent_hora.insert(0, hora_act)
            ent_hora.pack(fill="x", pady=(0, 8))

            tk.Label(
                frm, text="Servicio:", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 9)
            ).pack(anchor="w")
            cb_serv = ttk.Combobox(frm, width=25, state="readonly")
            cb_serv["values"] = list(dict_serv.keys())
            for k, v in dict_serv.items():
                if v[0] == id_serv_act:
                    cb_serv.set(k)
                    break
            cb_serv.pack(fill="x", pady=(0, 8))

            tk.Label(
                frm, text="Empleado:", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 9)
            ).pack(anchor="w")
            cb_emp = ttk.Combobox(frm, width=25, state="readonly")
            cb_emp.pack(fill="x", pady=(0, 8))

            tk.Label(
                frm, text="Precio ($):", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 9)
            ).pack(anchor="w")
            ent_precio = ttk.Entry(frm, width=25)
            ent_precio.insert(0, f"{float(precio_act or 0):.2f}")
            ent_precio.pack(fill="x", pady=(0, 8))

            var_atendida = tk.BooleanVar(value=(atendido_act or "NO").upper() == "SI")
            tk.Checkbutton(
                frm,
                text="☑ Marcar como ATENDIDA",
                variable=var_atendida,
                bg=BG_MAIN,
                fg=ACCENT_BRIGHT,
                selectcolor=BG_INPUT,
                activebackground=BG_MAIN,
            ).pack(anchor="w", pady=8)

            dict_emp_temp = {}

            def cargar_emps(evt=None):
                nonlocal dict_emp_temp
                sk = cb_serv.get()
                if sk not in dict_serv:
                    return
                id_s = dict_serv[sk][0]
                c2 = conectar_bd()
                cu2 = c2.cursor()
                cu2.execute(
                    """
                    SELECT e.id_empleado, e.nombres || ' ' || e.apellidos
                    FROM empleado e
                    JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                    WHERE es.id_servicio = %s AND UPPER(COALESCE(es.activo, 'SI')) = 'SI'
                    """,
                    (id_s,),
                )
                rr = cu2.fetchall()
                c2.close()
                dict_emp_temp = {r[1]: r[0] for r in rr}
                cb_emp["values"] = list(dict_emp_temp.keys())
                for k, v in dict_emp_temp.items():
                    if v == id_emp_act:
                        cb_emp.set(k)
                        break
                else:
                    if dict_emp_temp:
                        cb_emp.current(0)

            def al_cambiar_serv(evt=None):
                cargar_emps()
                sk = cb_serv.get()
                if sk in dict_serv:
                    ent_precio.delete(0, tk.END)
                    ent_precio.insert(0, f"{dict_serv[sk][1]:.2f}")

            cb_serv.bind("<<ComboboxSelected>>", al_cambiar_serv)
            cargar_emps()

            def guardar():
                nf = cb_fecha.get().strip()
                nh = ent_hora.get().strip()
                sk = cb_serv.get()
                ek = cb_emp.get()
                if not nf or not nh or sk not in dict_serv or ek not in dict_emp_temp:
                    messagebox.showwarning("Falta", "Completa todos los campos.", parent=win)
                    return
                try:
                    np = float(ent_precio.get().strip())
                except ValueError:
                    messagebox.showerror("Error", "Precio inválido.", parent=win)
                    return
                ns = dict_serv[sk][0]
                ne = dict_emp_temp[ek]
                na = "SI" if var_atendida.get() else "NO"

                def _db_save():
                    c3 = conectar_bd()
                    try:
                        cu3 = c3.cursor()
                        conflictos = [
                            (
                                """SELECT COUNT(*) FROM servicios_agendados sa
                                    JOIN agenda a ON sa.id_agenda = a.id_agenda
                                    WHERE sa.id_empleado=%s AND a.fecha_reserva=%s AND sa.hora=%s
                                    AND sa.id_ser_agen<>%s""",
                                (ne, nf, nh, id_ser_agen),
                                "Empleado ocupado en esa fecha/hora.",
                            ),
                            (
                                """SELECT COUNT(*) FROM servicios_agendados sa
                                    JOIN agenda a ON sa.id_agenda = a.id_agenda
                                    WHERE a.id_cliente=%s AND a.fecha_reserva=%s AND sa.hora=%s
                                    AND sa.id_ser_agen<>%s""",
                                (id_cli, nf, nh, id_ser_agen),
                                "Cliente ya tiene cita en la misma fecha/hora.",
                            ),
                            (
                                """SELECT COUNT(*) FROM servicios_agendados sa
                                    JOIN agenda a ON sa.id_agenda = a.id_agenda
                                    WHERE a.id_cliente=%s AND a.fecha_reserva=%s AND sa.id_servicio=%s
                                    AND sa.id_ser_agen<>%s""",
                                (id_cli, nf, ns, id_ser_agen),
                                "Cliente duplica el mismo servicio en la misma fecha.",
                            ),
                        ]
                        for q, args, msg in conflictos:
                            cu3.execute(q, args)
                            if cu3.fetchone()[0] > 0:
                                return (False, msg)

                        cu3.execute(
                            """UPDATE servicios_agendados
                               SET id_servicio=%s, id_empleado=%s, hora=%s,
                                   precio=%s, atendido=%s
                               WHERE id_ser_agen=%s""",
                            (ns, ne, nh, np, na, id_ser_agen),
                        )
                        cu3.execute(
                            "UPDATE agenda SET fecha_reserva=%s WHERE id_agenda=%s",
                            (nf, id_agenda),
                        )
                        cu3.execute(
                            "SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda=%s",
                            (id_agenda,),
                        )
                        sub = float(cu3.fetchone()[0] or 0.0)
                        cu3.execute(
                            "UPDATE agenda SET total=%s WHERE id_agenda=%s",
                            (sub + float(propina or 0.0), id_agenda),
                        )
                        c3.commit()
                        return (True, "Cita modificada.")
                    finally:
                        c3.close()

                def _after_save(res):
                    ok, msg = res
                    if not ok:
                        messagebox.showerror("Conflicto", msg, parent=win)
                        return
                    messagebox.showinfo("OK", msg, parent=win)
                    win.destroy()
                    self._cargar_informe_agenda()

                self._ejecutar_con_carga("Trabajando... guardando cambios", _db_save, on_success=_after_save)

            def eliminar():
                if not messagebox.askyesno("Eliminar", "¿Borrar esta cita?", parent=win):
                    return

                def _db_del():
                    c4 = conectar_bd()
                    try:
                        cu4 = c4.cursor()
                        cu4.execute(
                            "DELETE FROM servicios_agendados WHERE id_ser_agen=%s",
                            (id_ser_agen,),
                        )
                        cu4.execute(
                            "SELECT COUNT(*) FROM servicios_agendados WHERE id_agenda=%s",
                            (id_agenda,),
                        )
                        rest = cu4.fetchone()[0]
                        if rest == 0:
                            cu4.execute("DELETE FROM agenda WHERE id_agenda=%s", (id_agenda,))
                        else:
                            cu4.execute(
                                "SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda=%s",
                                (id_agenda,),
                            )
                            st = float(cu4.fetchone()[0] or 0.0)
                            cu4.execute(
                                "UPDATE agenda SET total=%s WHERE id_agenda=%s",
                                (st + float(propina or 0.0), id_agenda),
                            )
                        c4.commit()
                    finally:
                        c4.close()

                def _after_del(_):
                    messagebox.showinfo("OK", "Cita eliminada.", parent=win)
                    win.destroy()
                    self._cargar_informe_agenda()

                self._ejecutar_con_carga("Trabajando... eliminando cita", _db_del, on_success=_after_del)

            f_btn = tk.Frame(win, bg=BG_MAIN)
            f_btn.pack(fill="x", padx=20, pady=15)
            tk.Button(
                f_btn,
                text="💾 Guardar",
                command=guardar,
                bg=ACCENT,
                fg="#070605",
                font=("Segoe UI", 11, "bold"),
                relief="flat",
                cursor="hand2",
            ).pack(side="left", expand=True, fill="x", padx=3)
            tk.Button(
                f_btn,
                text="🗑 Eliminar",
                command=eliminar,
                bg=DANGER,
                fg="#FFF",
                font=("Segoe UI", 11, "bold"),
                relief="flat",
                cursor="hand2",
            ).pack(side="left", expand=True, fill="x", padx=3)
            tk.Button(
                f_btn,
                text="✖",
                command=win.destroy,
                bg=BG_CARD,
                fg=FG_PRIMARY,
                font=("Segoe UI", 11, "bold"),
                relief="flat",
                width=3,
                cursor="hand2",
            ).pack(side="left", padx=3)

        self._ejecutar_con_carga(
            "Trabajando... cargando datos de la cita",
            _cargar_datos,
            on_success=_abrir,
        )

    def _mostrar_ventana_agendar_desde_informe(self, fecha, hora):
        def _cargar_catalogos():
            conn = conectar_bd()
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC"
                )
                d_cli = {f"{r[1]} - {r[2]}": r[0] for r in cur.fetchall()}

                cur.execute(
                    "SELECT id_area, nom_area, nom_departamento FROM area "
                    "ORDER BY nom_area ASC, nom_departamento ASC"
                )
                d_area = {f"{r[1]} - {r[2] or 'General'}": r[0] for r in cur.fetchall()}

                cur.execute("SELECT id_empleado, nombres, apellidos FROM empleado ORDER BY nombres ASC, apellidos ASC")
                d_emp = {f"{r[1]} {r[2]}": r[0] for r in cur.fetchall()}
                return d_cli, d_area, d_emp
            finally:
                conn.close()

        def _abrir_modal(catalogos):
            d_cli, d_area, d_emp = catalogos
            self.dict_clientes = d_cli
            self.dict_areas = d_area
            self.dict_empleados = d_emp

            win = tk.Toplevel(self)
            win.title(f"Agendar Cita — BAR SAP ({fecha} {hora})")
            win.geometry("410x675")
            win.configure(bg=BG_MAIN)
            win.transient(self)
            win.grab_set()

            tk.Label(
                win,
                text=f"📅 {fecha}   🕒 {hora}",
                bg=BG_MAIN,
                fg=ACCENT_BRIGHT,
                font=("Segoe UI", 13, "bold"),
            ).pack(pady=(15, 10))

            f_cli_hdr = tk.Frame(win, bg=BG_MAIN)
            f_cli_hdr.pack(fill="x", padx=20, pady=(0, 4))
            tk.Label(
                f_cli_hdr, text="Cliente:", bg=BG_MAIN, fg=FG_SECONDARY, font=("Segoe UI", 10, "bold")
            ).pack(side="left")

            cb_cli = ttk.Combobox(win, state="readonly", width=40)
            cb_cli["values"] = list(d_cli.keys())
            cb_cli.pack(padx=20, pady=(0, 12))

            def _seleccionar_cliente_actual():
                if self.cliente_actual:
                    for k in cb_cli["values"]:
                        if self.cliente_actual["celular"] in k:
                            cb_cli.set(k)
                            break

            def _nuevo_cliente_y_refrescar():
                def _on_reg():
                    def _recargar_clientes():
                        c = conectar_bd()
                        try:
                            cu = c.cursor()
                            cu.execute(
                                "SELECT id_cliente, nombre_apellido, nro_celular FROM cliente ORDER BY nombre_apellido ASC"
                            )
                            return {f"{r[1]} - {r[2]}": r[0] for r in cu.fetchall()}
                        finally:
                            c.close()

                    def _aplicar_clientes(nuevos_cli):
                        d_cli.clear()
                        d_cli.update(nuevos_cli)
                        self.dict_clientes = d_cli
                        cb_cli["values"] = list(d_cli.keys())
                        _seleccionar_cliente_actual()

                    self._ejecutar_con_carga(
                        "Trabajando... actualizando clientes",
                        _recargar_clientes,
                        on_success=_aplicar_clientes,
                    )

                self.abrir_ventana_registro(parent_win=win, on_registered=_on_reg)

            tk.Button(
                f_cli_hdr,
                text="+ Nuevo cliente",
                command=_nuevo_cliente_y_refrescar,
                bg=BG_CARD,
                fg=ACCENT_BRIGHT,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                highlightthickness=1,
                highlightbackground=ACCENT2,
                padx=8,
                pady=2,
                cursor="hand2",
            ).pack(side="right")

            _seleccionar_cliente_actual()

            nb = ttk.Notebook(win)
            nb.pack(fill="x", padx=20)

            t1 = tk.Frame(nb, bg=BG_CARD)
            t2 = tk.Frame(nb, bg=BG_CARD)
            nb.add(t1, text="Por Área")
            nb.add(t2, text="Por Empleado")

            tk.Label(t1, text="Área:", bg=BG_CARD, fg=FG_SECONDARY).pack(anchor="w", padx=12, pady=(8, 2))
            cb_a1 = ttk.Combobox(t1, state="readonly", width=35)
            cb_a1["values"] = list(d_area.keys())
            cb_a1.pack(padx=12)
            tk.Label(t1, text="Servicio:", bg=BG_CARD, fg=FG_SECONDARY).pack(anchor="w", padx=12, pady=(8, 2))
            cb_s1 = ttk.Combobox(t1, state="readonly", width=35)
            cb_s1.pack(padx=12, pady=(0, 12))

            d_sa = {}

            def carga_serv_area(evt=None):
                a = cb_a1.get()
                if a not in d_area:
                    return
                c = conectar_bd()
                cu = c.cursor()
                cu.execute(
                    "SELECT id_servicio, nom_servicio, estilo, precio "
                    "FROM servicio WHERE id_area=%s ORDER BY nom_servicio ASC",
                    (d_area[a],),
                )
                filas = cu.fetchall()
                c.close()
                d_sa.clear()
                d_sa.update({
                    f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}": (r[0], float(r[3] or 0))
                    for r in filas
                })
                cb_s1["values"] = list(d_sa.keys())
                cb_s1.set("")

            cb_a1.bind("<<ComboboxSelected>>", carga_serv_area)

            tk.Label(t2, text="Empleado:", bg=BG_CARD, fg=FG_SECONDARY).pack(anchor="w", padx=12, pady=(8, 2))
            cb_e2 = ttk.Combobox(t2, state="readonly", width=35)
            cb_e2["values"] = list(d_emp.keys())
            cb_e2.pack(padx=12)
            tk.Label(t2, text="Servicio:", bg=BG_CARD, fg=FG_SECONDARY).pack(anchor="w", padx=12, pady=(8, 2))
            cb_s2 = ttk.Combobox(t2, state="readonly", width=35)
            cb_s2.pack(padx=12, pady=(0, 12))

            d_se = {}

            def carga_serv_emp(evt=None):
                e = cb_e2.get()
                if e not in d_emp:
                    return
                c = conectar_bd()
                cu = c.cursor()
                cu.execute(
                    """SELECT s.id_servicio, s.nom_servicio, s.estilo, s.precio
                          FROM servicio s
                          JOIN empleado_servicio es ON s.id_servicio = es.id_servicio
                          WHERE es.id_empleado=%s AND UPPER(COALESCE(es.activo, 'SI'))='SI'
                          ORDER BY s.nom_servicio ASC""",
                    (d_emp[e],),
                )
                filas = cu.fetchall()
                c.close()
                d_se.clear()
                d_se.update({
                    f"{r[1]} [{r[2] or 'Estándar'}] - ${float(r[3] or 0):.2f}": (r[0], float(r[3] or 0))
                    for r in filas
                })
                cb_s2["values"] = list(d_se.keys())
                cb_s2.set("")

            cb_e2.bind("<<ComboboxSelected>>", carga_serv_emp)

            def agendar():
                cs = cb_cli.get()
                if cs not in d_cli:
                    messagebox.showwarning("Falta", "Selecciona un cliente.", parent=win)
                    return
                id_cli = d_cli[cs]
                modo = nb.index(nb.select())
                id_emp = None

                if modo == 0:
                    sk = cb_s1.get()
                    if sk not in d_sa:
                        messagebox.showwarning("Falta", "Selecciona área y servicio.", parent=win)
                        return
                    id_serv, precio = d_sa[sk]
                else:
                    ek = cb_e2.get()
                    sk = cb_s2.get()
                    if ek not in d_emp or sk not in d_se:
                        messagebox.showwarning("Falta", "Selecciona empleado y servicio.", parent=win)
                        return
                    id_emp = d_emp[ek]
                    id_serv, precio = d_se[sk]

                def _db_agendar():
                    c = conectar_bd()
                    try:
                        cu = c.cursor()
                        cu.execute(
                            """SELECT COUNT(*) FROM servicios_agendados sa
                                  JOIN agenda a ON sa.id_agenda = a.id_agenda
                                  WHERE a.id_cliente=%s AND a.fecha_reserva=%s""",
                            (id_cli, fecha),
                        )
                        if cu.fetchone()[0] >= 3:
                            return (False, "Límite alcanzado: máximo 3 servicios por día por cliente.")

                        cu.execute(
                            """SELECT COUNT(*) FROM servicios_agendados sa
                                  JOIN agenda a ON sa.id_agenda = a.id_agenda
                                  WHERE a.id_cliente=%s AND a.fecha_reserva=%s AND sa.hora=%s""",
                            (id_cli, fecha, hora),
                        )
                        if cu.fetchone()[0] > 0:
                            return (False, "El cliente ya tiene una cita agendada en esta hora.")

                        emp_asignado = id_emp
                        if emp_asignado is None:
                            cu.execute(
                                """SELECT e.id_empleado FROM empleado e
                                      JOIN empleado_servicio es ON e.id_empleado = es.id_empleado
                                      WHERE es.id_servicio=%s AND UPPER(COALESCE(es.activo, 'SI'))='SI'""",
                                (id_serv,),
                            )
                            for e_cand in [r[0] for r in cu.fetchall()]:
                                if not self._empleado_ocupado(e_cand, fecha, hora, cu):
                                    emp_asignado = e_cand
                                    break
                            if emp_asignado is None:
                                return (False, "No hay empleado disponible para este servicio.")
                        else:
                            if self._empleado_ocupado(emp_asignado, fecha, hora, cu):
                                return (False, "El empleado seleccionado ya está ocupado a esa hora.")

                        fs = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        cu.execute(
                            "SELECT id_agenda FROM agenda WHERE id_cliente=%s AND fecha_reserva=%s "
                            "ORDER BY id_agenda DESC LIMIT 1",
                            (id_cli, fecha),
                        )
                        r = cu.fetchone()
                        if r:
                            id_ag = r[0]
                            cu.execute(
                                """INSERT INTO servicios_agendados
                                      (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                                      VALUES (%s,%s,%s,%s,%s,'NO')""",
                                (id_ag, id_serv, emp_asignado, hora, precio),
                            )
                            cu.execute(
                                "SELECT SUM(precio) FROM servicios_agendados WHERE id_agenda=%s",
                                (id_ag,),
                            )
                            sub = float(cu.fetchone()[0] or 0.0)
                            cu.execute("UPDATE agenda SET total=%s WHERE id_agenda=%s", (sub, id_ag))
                        else:
                            cu.execute(
                                """INSERT INTO agenda
                                      (id_cliente, fecha_sistem, fecha_reserva, total, propina)
                                      VALUES (%s,%s,%s,%s,0) RETURNING id_agenda""",
                                (id_cli, fs, fecha, precio),
                            )
                            id_ag = cu.fetchone()[0]
                            cu.execute(
                                """INSERT INTO servicios_agendados
                                      (id_agenda, id_servicio, id_empleado, hora, precio, atendido)
                                      VALUES (%s,%s,%s,%s,%s,'NO')""",
                                (id_ag, id_serv, emp_asignado, hora, precio),
                            )
                        c.commit()
                        return (True, f"Cita agendada para las {hora}.")
                    finally:
                        c.close()

                def _after_agendar(res):
                    ok, msg = res
                    if not ok:
                        messagebox.showwarning("Aviso", msg, parent=win)
                        return
                    messagebox.showinfo("OK", msg, parent=win)
                    win.destroy()
                    self._cargar_informe_agenda()

                self._ejecutar_con_carga("Trabajando... agendando cita", _db_agendar, on_success=_after_agendar)

            tk.Button(
                win,
                text="✅  AGENDAR CITA",
                command=agendar,
                bg=ACCENT,
                fg="#070605",
                font=("Segoe UI", 12, "bold"),
                relief="flat",
                cursor="hand2",
                pady=8,
            ).pack(fill="x", padx=20, pady=20)
            tk.Button(
                win,
                text="←  Cancelar",
                command=win.destroy,
                bg=BG_CARD,
                fg=FG_SECONDARY,
                font=("Segoe UI", 10),
                relief="flat",
                cursor="hand2",
                pady=6,
            ).pack(fill="x", padx=20, pady=(0, 15))

        self._ejecutar_con_carga(
            "Trabajando... cargando catálogos",
            _cargar_catalogos,
            on_success=_abrir_modal,
        )

    # ==================================================================
    # ALARMAS EN SEGUNDO PLANO
    # ==================================================================
    def _reproducir_tono_async(self, tono):
        def _play():
            try:
                if HAS_WINSOUND:
                    if tono == "Beep Corto":
                        winsound.Beep(700, 350)
                    elif tono == "Beep Doble":
                        winsound.Beep(900, 200)
                        time.sleep(0.1)
                        winsound.Beep(900, 200)
                    else:
                        for _ in range(3):
                            winsound.Beep(1100, 350)
                            time.sleep(0.12)
            except Exception:
                pass

        threading.Thread(target=_play, daemon=True).start()
        try:
            self.bell()
        except Exception:
            pass

    def _poll_alarmas(self):
        try:
            ahora = datetime.datetime.now()
            for alarma in self.alarmas:
                if not alarma["activa"] or alarma["disparada"]:
                    continue
                try:
                    fh = datetime.datetime.strptime(
                        f"{alarma['fecha_reserva']} {alarma['hora_reserva']}",
                        "%Y-%m-%d %H:%M",
                    )
                except ValueError:
                    continue
                target = fh - datetime.timedelta(minutes=alarma["minutos_antes"])
                if ahora >= target:
                    alarma["disparada"] = True
                    self._disparar_alarma(alarma)
        except Exception:
            pass
        self.timer_alarmas = self.after(20000, self._poll_alarmas)

    def _disparar_alarma(self, alarma):
        self._reproducir_tono_async(alarma["tono"])
        messagebox.showinfo(
            "🔔 Recordatorio",
            f"Tu cita es a las {alarma['hora_reserva']} el "
            f"{alarma['fecha_reserva']}.\n(Faltan {alarma['minutos_antes']} min)",
        )


# ==============================================================================
# PUNTO DE ENTRADA
# ==============================================================================
if __name__ == "__main__":
    try:
        app = AppMovil()
        app.mainloop()
    except Exception as e:
        print(f"[ERROR]: {e}", file=sys.stderr)

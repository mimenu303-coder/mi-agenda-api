"""
BAR SAP — Contenedor Android (Buildozer + Kivy + WebView)
Inicia el servidor Flask de `app_movil_web.py` en segundo plano y carga
la interfaz web en un WebView nativo de Android (con manejo limpio de
navegación atrás, reintento y respaldo a navegador externo).
"""

import os
import socket
import threading
import webbrowser

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.utils import platform

import app_movil_web

APP_HOST = os.environ.get("APP_HOST", "127.0.0.1")
APP_PORT = int(os.environ.get("PORT", "8000"))
APP_URL = f"http://{APP_HOST}:{APP_PORT}/"


def _puerto_disponible(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _arrancar_flask():
    app_movil_web.app.run(
        host=APP_HOST,
        port=APP_PORT,
        debug=False,
        use_reloader=False,
        threaded=True,
    )


class BarSapBuildozerApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._webview = None
        self._webview_ready = False
        self._flask_thread = None
        self._intentos = 0

    def build(self):
        self.title = "BAR SAP"
        Window.clearcolor = (0.027, 0.024, 0.020, 1.0)
        Window.bind(on_keyboard=self._on_teclado)

        root = BoxLayout(orientation="vertical", padding=18, spacing=12)

        self._lbl_estado = Label(
            text="BAR SAP\nIniciando motor local y conexión Neon...",
            halign="center",
            valign="middle",
            color=(0.992, 0.902, 0.541, 1.0),
            font_size="16sp",
        )
        root.add_widget(self._lbl_estado)

        btn_reintentar = Button(
            text="🔄 Reintentar carga",
            size_hint_y=None,
            height="48dp",
            background_normal="",
            background_color=(0.961, 0.620, 0.043, 1.0),
            color=(0.027, 0.024, 0.020, 1.0),
            bold=True,
        )
        btn_reintentar.bind(on_press=lambda *_: self._comprobar_servidor())
        root.add_widget(btn_reintentar)

        btn_navegador = Button(
            text="🌐 Abrir en navegador",
            size_hint_y=None,
            height="44dp",
            background_normal="",
            background_color=(0.086, 0.071, 0.055, 1.0),
            color=(0.992, 0.902, 0.541, 1.0),
        )
        btn_navegador.bind(on_press=lambda *_: self._abrir_navegador())
        root.add_widget(btn_navegador)

        self._flask_thread = threading.Thread(target=_arrancar_flask, daemon=True)
        self._flask_thread.start()

        Clock.schedule_once(lambda *_: self._comprobar_servidor(), 0.5)
        return root

    def _comprobar_servidor(self):
        if _puerto_disponible(APP_HOST, APP_PORT):
            self._abrir_webview()
            return

        self._intentos += 1
        if self._intentos <= 30:
            self._lbl_estado.text = (
                f"BAR SAP\nLevantando servidor local ({APP_URL})...\n"
                f"Intento {self._intentos}/30"
            )
            Clock.schedule_once(lambda *_: self._comprobar_servidor(), 0.4)
        else:
            self._lbl_estado.text = (
                "No se pudo confirmar el puerto local automáticamente.\n"
                "Pulsa 'Reintentar carga' o 'Abrir en navegador'."
            )

    def _abrir_webview(self):
        if self._webview_ready:
            return

        if platform == "android":
            try:
                from android.runnable import run_on_ui_thread
                from jnius import autoclass

                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                WebChromeClient = autoclass("android.webkit.WebChromeClient")
                activity = autoclass("org.kivy.android.PythonActivity").mActivity

                @run_on_ui_thread
                def _montar_en_ui():
                    wv = WebView(activity)
                    settings = wv.getSettings()
                    settings.setJavaScriptEnabled(True)
                    settings.setDomStorageEnabled(True)
                    settings.setDatabaseEnabled(True)
                    settings.setUseWideViewPort(True)
                    settings.setLoadWithOverviewMode(True)
                    settings.setAllowFileAccess(True)
                    settings.setMixedContentMode(0)
                    wv.setWebViewClient(WebViewClient())
                    wv.setWebChromeClient(WebChromeClient())
                    activity.setContentView(wv)
                    wv.loadUrl(APP_URL)
                    self._webview = wv
                    self._webview_ready = True

                _montar_en_ui()
                return
            except Exception as exc:
                self._lbl_estado.text = (
                    f"WebView no disponible ({exc}).\n"
                    f"Puedes abrir {APP_URL} en el navegador."
                )
                return

        self._lbl_estado.text = (
            f"Servidor Flask activo en {APP_URL}\n"
            "Listo para compilar con Buildozer para Android."
        )

    def _on_teclado(self, _window, key, *_args):
        # Tecla Atrás en Android (código 27 / Escape)
        if key == 27 and platform == "android" and self._webview is not None:
            try:
                from android.runnable import run_on_ui_thread

                @run_on_ui_thread
                def _ir_atras():
                    if self._webview.canGoBack():
                        self._webview.goBack()

                _ir_atras()
                return True
            except Exception:
                pass
        return False

    def _abrir_navegador(self):
        if platform == "android":
            try:
                from jnius import autoclass

                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(APP_URL))
                activity.startActivity(intent)
                return
            except Exception:
                pass
        webbrowser.open(APP_URL)

    def on_pause(self):
        if self._webview is not None and platform == "android":
            try:
                from android.runnable import run_on_ui_thread

                @run_on_ui_thread
                def _pausar():
                    self._webview.onPause()

                _pausar()
            except Exception:
                pass
        return True

    def on_resume(self):
        if self._webview is not None and platform == "android":
            try:
                from android.runnable import run_on_ui_thread

                @run_on_ui_thread
                def _reanudar():
                    self._webview.onResume()

                _reanudar()
            except Exception:
                pass


if __name__ == "__main__":
    BarSapBuildozerApp().run()

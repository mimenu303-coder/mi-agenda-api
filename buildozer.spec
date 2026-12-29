[app]

title = BAR SAP
package.name = barsap
package.domain = org.barsap.app
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,html,css,js,json
version = 1.0.0

requirements = python3,kivy,flask,werkzeug,jinja2,click,itsdangerous,blinker,psycopg2-binary,pyjnius,android

orientation = portrait
fullscreen = 0
android.presplash_color = #070605
android.accent_color = #F59E0B
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 34
android.minapi = 24
android.archs = arm64-v8a
android.allow_backup = True

[buildozer]

log_level = 2
warn_on_root = 1
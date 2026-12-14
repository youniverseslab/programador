"""YOUNIVERSES – programador de YouTube. Panel local en http://localhost:5000

Sube el vídeo en cuanto lo programas y YouTube lo publica solo a la hora elegida.
Cuando aparece «Programado», ya puedes cerrar el programa y apagar el PC.
"""
import json
import os
import queue
import secrets
import socket
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime, timezone

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

import youtube

# Versión portable (.exe): los recursos van dentro del programa y tus datos en una carpeta junto al .exe.
# Nada se guarda en el registro ni en AppData: para quitarlo todo basta con borrar el .exe y esa carpeta.
FROZEN = getattr(sys, "frozen", False)
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
BASE = youtube.DATA
MEDIA = os.path.join(BASE, "media")
QUEUE_FILE = os.path.join(BASE, "cola.json")
if FROZEN and sys.stdout is None:  # sin ventana de consola: los mensajes no van a ningún sitio
    sys.stdout = sys.stderr = open(os.devnull, "w")
PORT = 5000
WEB = "https://youniverseslab.github.io"
REDIRECT = f"http://localhost:{PORT}/oauth"
os.makedirs(MEDIA, exist_ok=True)

app = Flask(__name__, template_folder=os.path.join(RES, "templates"), static_folder=os.path.join(RES, "static"))
app.secret_key = youtube.get_config().get("secret") or secrets.token_hex(32)

CATEGORIES = [
    ("22", "Gente y blogs"), ("24", "Entretenimiento"), ("20", "Videojuegos"), ("10", "Música"),
    ("23", "Comedia"), ("27", "Educación"), ("28", "Ciencia y tecnología"), ("26", "Consejos y estilo"),
    ("17", "Deportes"), ("19", "Viajes y eventos"), ("1", "Cine y animación"), ("2", "Motor"),
    ("15", "Mascotas y animales"), ("25", "Noticias y política"),
]
STATUS = {"en_cola": "En cola", "subiendo": "Subiendo", "programado": "Programado",
          "publicado": "Publicado", "error": "Error"}

# ---------- lista de vídeos (cola.json) ----------

_lock = threading.Lock()
_jobs = queue.Queue()


def load_items():
    if not os.path.exists(QUEUE_FILE):
        return []
    with open(QUEUE_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_items(items):
    with open(QUEUE_FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
    os.replace(QUEUE_FILE + ".tmp", QUEUE_FILE)


def update(item_id, **fields):
    with _lock:
        items = load_items()
        for it in items:
            if it["id"] == item_id:
                it.update(fields)
                save_items(items)
                return it


def get(item_id):
    return next((i for i in load_items() if i["id"] == item_id), None)


# ---------- subidas en segundo plano ----------

def worker():
    while True:
        item_id = _jobs.get()
        item = get(item_id)
        if not item or item["status"] not in ("en_cola", "subiendo"):
            continue
        update(item_id, status="subiendo", message="Preparando…")
        try:
            vid, status, note = youtube.upload(item, lambda m: update(item_id, message=m))
            when = datetime.fromisoformat(item["scheduled_utc"]).astimezone().strftime("%d/%m/%Y a las %H:%M")
            msg = (f"Listo. YouTube lo publicará el {when}. Ya puedes apagar el PC." if status == "programado"
                   else "Publicado.") + note
            update(item_id, status=status, video_id=vid, message=msg)
            # La copia local ya no hace falta.
            for p in (item["video_path"], item.get("thumb_path")):
                if p and p.startswith(MEDIA) and os.path.exists(p):
                    os.remove(p)
        except youtube.YTError as e:
            update(item_id, status="error", message=str(e))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            update(item_id, status="error", message=f"Error inesperado: {e}")


def mark_published():
    """Lo programado cuya hora ya pasó se muestra como publicado."""
    now = datetime.now(timezone.utc)
    with _lock:
        items = load_items()
        changed = False
        for it in items:
            if it["status"] == "programado" and datetime.fromisoformat(it["scheduled_utc"]) <= now:
                it["status"], it["message"], changed = "publicado", "Publicado por YouTube a su hora.", True
        if changed:
            save_items(items)
        return items


# ---------- páginas ----------

@app.context_processor
def _ctx():
    return {"WEB": WEB}


@app.template_filter("local")
def local(iso):
    return datetime.fromisoformat(iso).astimezone().strftime("%a %d/%m/%Y %H:%M")


@app.route("/salir", methods=["POST"])
def salir():
    """Cierra el programa (en la versión portable no hay ventana que cerrar)."""
    threading.Timer(0.6, lambda: os._exit(0)).start()
    return "<!doctype html><meta charset=utf-8><title>YOUNIVERSES</title><body style='font-family:system-ui;text-align:center;margin-top:20vh'><h2>Programador cerrado</h2><p>Ya puedes cerrar esta pestaña.</p>"


@app.route("/")
def index():
    items = sorted(mark_published(), key=lambda i: i["scheduled_utc"], reverse=True)
    busy = any(i["status"] in ("en_cola", "subiendo") for i in items)
    return render_template("index.html", items=items, channel=youtube.connected_channel(),
                           categories=CATEGORIES, STATUS=STATUS, busy=busy)


@app.post("/programar")
def schedule():
    f = request.form
    errors = []
    if not youtube.connected_channel():
        errors.append("Primero conecta tu canal en «Cuenta».")
    video = request.files.get("video")
    if not video or not video.filename:
        errors.append("Elige un archivo de vídeo.")
    if not f.get("title", "").strip():
        errors.append("Falta el título.")
    try:
        when = datetime.fromisoformat(f["when"]).astimezone()  # hora de tu PC
    except (KeyError, ValueError):
        errors.append("Fecha u hora no válidas.")
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("index"))

    def save(fs):
        path = os.path.join(MEDIA, f"{int(time.time())}_{secrets.token_hex(3)}_{secure_filename(fs.filename) or 'archivo'}")
        fs.save(path)
        return path

    thumb = request.files.get("thumb")
    item = {
        "id": secrets.token_hex(6),
        "kind": "short" if f.get("kind") == "short" else "normal",
        "title": f["title"].strip(),
        "description": f.get("description", "").strip(),
        "tags": f.get("tags", ""),
        "category": f.get("category", "22"),
        "privacy": f.get("privacy", "public"),
        "language": f.get("language", "es").strip(),
        "made_for_kids": f.get("made_for_kids") == "on",
        "synthetic": f.get("synthetic") == "on",
        "notify": f.get("notify") == "on",
        "scheduled_utc": when.astimezone(timezone.utc).replace(microsecond=0).isoformat(),
        "video_path": save(video),
        "video_name": video.filename,
        "thumb_path": save(thumb) if thumb and thumb.filename else None,
        "status": "en_cola",
        "message": "Esperando turno para subir…",
        "video_id": None,
    }
    with _lock:
        items = load_items()
        items.append(item)
        save_items(items)
    _jobs.put(item["id"])
    flash("Vídeo añadido. Se está subiendo; no cierres el programa hasta que ponga «Programado».", "ok")
    return redirect(url_for("index"))


@app.post("/reintentar/<item_id>")
def retry(item_id):
    update(item_id, status="en_cola", message="Reintentando…")
    _jobs.put(item_id)
    return redirect(url_for("index"))


@app.post("/quitar/<item_id>")
def remove(item_id):
    with _lock:
        items = load_items()
        it = next((i for i in items if i["id"] == item_id), None)
        if it and it["status"] != "subiendo":
            for p in (it.get("video_path"), it.get("thumb_path")):
                if p and p.startswith(MEDIA) and os.path.exists(p):
                    os.remove(p)
            save_items([i for i in items if i["id"] != item_id])
    flash("Quitado de la lista. Si ya estaba subido, sigue en YouTube Studio.", "ok")
    return redirect(url_for("index"))


@app.route("/cuenta", methods=["GET", "POST"])
def account():
    if request.method == "POST":
        youtube.save_config(request.form.get("client_id", ""), request.form.get("client_secret", ""))
        flash("Credenciales guardadas. Ahora pulsa «Conectar con Google».", "ok")
        return redirect(url_for("account"))
    return render_template("cuenta.html", cfg=youtube.get_config(), incluido=bool(youtube.cliente_incluido()), channel=youtube.connected_channel(),
                           redirect_uri=REDIRECT)


@app.route("/conectar")
def connect():
    if not youtube.get_config()["client_id"]:
        flash("Falta el archivo cliente_google.json en la carpeta del programa (o tus propias credenciales en «Cuenta»).", "error")
        return redirect(url_for("account"))
    session["state"] = secrets.token_urlsafe(16)
    return redirect(youtube.auth_url(REDIRECT, session["state"]))


@app.route("/oauth")
def oauth():
    if request.args.get("error"):
        flash(f"Google devolvió un error: {request.args['error']}", "error")
    elif request.args.get("state") != session.get("state"):
        flash("La respuesta de Google no coincide. Inténtalo otra vez.", "error")
    else:
        try:
            flash(f"Conectado al canal «{youtube.exchange_code(request.args['code'], REDIRECT)}».", "ok")
        except youtube.YTError as e:
            flash(str(e), "error")
    return redirect(url_for("account"))


@app.post("/desconectar")
def disconnect():
    youtube.disconnect()
    flash("Acceso revocado y cuenta desconectada.", "ok")
    return redirect(url_for("account"))


@app.post("/borrar-datos")
def delete_all():
    """Revoca el acceso y borra credenciales, lista de vídeos y archivos temporales."""
    if any(i["status"] == "subiendo" for i in load_items()):
        flash("Espera a que termine la subida en curso.", "error")
        return redirect(url_for("account"))
    youtube.disconnect()
    with _lock:
        save_items([])
    for name in os.listdir(MEDIA):
        try:
            os.remove(os.path.join(MEDIA, name))
        except OSError:
            pass
    flash("Se han borrado todos tus datos de este ordenador.", "ok")
    return redirect(url_for("account"))


# ---------- arranque ----------

def _safe(fn):
    try:
        fn()
    except Exception:  # noqa: BLE001
        pass


def main():
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:  # ya está abierto
            webbrowser.open(f"http://localhost:{PORT}")
            return
    # Si se cerró a mitad de una subida, la reanuda.
    for it in load_items():
        if it["status"] in ("en_cola", "subiendo"):
            update(it["id"], status="en_cola", message="Reanudando subida…")
            _jobs.put(it["id"])
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=lambda: _safe(youtube.refresh_channel_name), daemon=True).start()
    threading.Timer(1.2, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    print(f"YOUNIVERSES en http://localhost:{PORT}  (pulsa «Salir» en el panel o cierra esta ventana)")
    app.run(host="127.0.0.1", port=PORT, threaded=True)


if __name__ == "__main__":
    main()

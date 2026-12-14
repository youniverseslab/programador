"""YOUNIVERSES – conexión con YouTube Data API v3: inicio de sesión y subida programada."""
import json
import os
import time
import urllib.parse
from datetime import datetime, timedelta, timezone

import requests

import sys

# Recursos (lo que va dentro del programa) y datos (lo tuyo). En la versión portable (.exe), los datos van en
# una carpeta junto al .exe; ejecutándolo con Python, en la propia carpeta del programa.
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA = (os.path.join(os.path.dirname(sys.executable), "Programador-datos") if getattr(sys, "frozen", False)
        else os.path.dirname(os.path.abspath(__file__)))
BASE = DATA
CONFIG = os.path.join(DATA, "config.json")
TOKEN = os.path.join(DATA, "token.json")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
API = "https://www.googleapis.com/youtube/v3"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
CHUNK = 8 * 1024 * 1024  # múltiplo de 256 KB, como exige Google


class YTError(Exception):
    pass


# ---------- archivos locales ----------

def _read(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)


CLIENTE = os.path.join(BASE, "cliente_google.json")  # cliente OAuth de YOUNIVERSES (tipo «App de escritorio»); no se sube a GitHub


def cliente_incluido():
    """Lee el cliente de Google que acompaña al programa (el JSON que descarga Google Cloud)."""
    rutas = [os.path.join(RES, "cliente_google.json"), CLIENTE]
    for carpeta in {RES, DATA}:
        if os.path.isdir(carpeta):
            rutas += sorted(os.path.join(carpeta, f) for f in os.listdir(carpeta)
                            if f.startswith("client_secret") and f.endswith(".json"))
    for ruta in rutas:
        datos = _read(ruta)
        c = datos.get("installed") or datos.get("web") or {}
        if c.get("client_id") and c.get("client_secret"):
            return {"client_id": c["client_id"], "client_secret": c["client_secret"]}
    return None


def get_config():
    cfg = {"client_id": "", "client_secret": "", **_read(CONFIG)}
    cfg["propias"] = bool(cfg["client_id"])
    if not cfg["client_id"]:
        cfg.update(cliente_incluido() or {})  # si no has puesto credenciales propias, usa las de YOUNIVERSES
    return cfg


def save_config(client_id, client_secret):
    cfg = get_config()
    cfg.update(client_id=client_id.strip(), client_secret=client_secret.strip())
    _write(CONFIG, cfg)


def connected_channel():
    tok = _read(TOKEN)
    return tok.get("channel") if tok.get("refresh_token") else None


REVOKE_URL = "https://oauth2.googleapis.com/revoke"


def disconnect():
    """Revoca el acceso ante Google y borra las credenciales locales."""
    tok = _read(TOKEN)
    t = tok.get("refresh_token") or tok.get("access_token")
    if t:
        try:
            requests.post(REVOKE_URL, params={"token": t}, timeout=15,
                          headers={"Content-Type": "application/x-www-form-urlencoded"})
        except requests.RequestException:
            pass  # aunque no haya internet, las credenciales locales se borran igualmente
    if os.path.exists(TOKEN):
        os.remove(TOKEN)


def refresh_channel_name():
    """Vuelve a consultar el nombre del canal (no se guardan datos de la API más de lo necesario)."""
    tok = _read(TOKEN)
    if not tok.get("refresh_token"):
        return
    r = requests.get(f"{API}/channels", params={"part": "snippet", "mine": "true"}, headers=_h(), timeout=30)
    if r.ok and r.json().get("items"):
        tok = _read(TOKEN)
        tok["channel"] = r.json()["items"][0]["snippet"]["title"]
        _write(TOKEN, tok)


def _check(r, what):
    if r.status_code >= 400:
        try:
            err = r.json().get("error", {})
            msg = err.get("message") if isinstance(err, dict) else str(err)
        except ValueError:
            msg = r.text[:300]
        if r.status_code == 403 and "quota" in (msg or "").lower():
            msg = "Has agotado la cuota diaria de la API de YouTube. Vuelve a intentarlo mañana."
        raise YTError(f"{what}: {msg} (HTTP {r.status_code})")
    return r


# ---------- inicio de sesión ----------

def auth_url(redirect_uri, state):
    params = {
        "client_id": get_config()["client_id"], "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPES, "access_type": "offline", "prompt": "consent", "state": state,
    }
    return AUTH_URL + "?" + urllib.parse.urlencode(params)


def exchange_code(code, redirect_uri):
    cfg = get_config()
    r = requests.post(TOKEN_URL, timeout=30, data={
        "code": code, "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    })
    _check(r, "No se pudo conectar con Google")
    tok = r.json()
    tok["expires_at"] = time.time() + tok.get("expires_in", 3600) - 60
    _write(TOKEN, tok)
    r = requests.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=30)
    items = r.json().get("items", []) if r.ok else []
    tok["channel"] = items[0]["snippet"]["title"] if items else "Conectado"
    _write(TOKEN, tok)
    return tok["channel"]


def _access_token():
    tok = _read(TOKEN)
    if not tok.get("refresh_token"):
        raise YTError("YouTube no está conectado. Ve a «Cuenta» y conéctalo.")
    if time.time() < tok.get("expires_at", 0):
        return tok["access_token"]
    cfg = get_config()
    r = requests.post(TOKEN_URL, timeout=30, data={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "refresh_token": tok["refresh_token"], "grant_type": "refresh_token",
    })
    if r.status_code == 400 and "invalid_grant" in r.text:
        raise YTError("Google ha retirado el acceso (si tu app está en modo «Prueba», caduca a los 7 días). "
                      "Vuelve a conectar la cuenta.")
    _check(r, "No se pudo renovar el acceso a YouTube")
    tok["access_token"] = r.json()["access_token"]
    tok["expires_at"] = time.time() + r.json().get("expires_in", 3600) - 60
    _write(TOKEN, tok)
    return tok["access_token"]


def _h(extra=None):
    return {"Authorization": f"Bearer {_access_token()}", **(extra or {})}


# ---------- subida ----------

def upload(item, progress):
    """Sube el vídeo. Si la fecha es futura, queda privado con publishAt y YouTube lo publica solo."""
    path = item["video_path"]
    if not os.path.exists(path):
        raise YTError("No encuentro el archivo de vídeo.")
    size = os.path.getsize(path)

    title = item["title"].strip()
    description = item["description"]
    if item["kind"] == "short" and "#shorts" not in (title + description).lower():
        description = (description + "\n\n#Shorts").strip()

    when = datetime.fromisoformat(item["scheduled_utc"])
    future = when > datetime.now(timezone.utc) + timedelta(minutes=2)
    status = {
        "selfDeclaredMadeForKids": item["made_for_kids"],
        "containsSyntheticMedia": item["synthetic"],
        "embeddable": True,
        "license": "youtube",
    }
    if future and item["privacy"] != "private":
        status["privacyStatus"] = "private"
        status["publishAt"] = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        status["privacyStatus"] = item["privacy"]

    snippet = {"title": title[:100], "description": description[:5000], "categoryId": item["category"]}
    tags = [t.strip() for t in item["tags"].split(",") if t.strip()]
    if tags:
        snippet["tags"] = tags
    if item.get("language"):
        snippet["defaultLanguage"] = snippet["defaultAudioLanguage"] = item["language"]

    progress("Iniciando subida…")
    r = requests.post(UPLOAD_URL, timeout=60,
                      params={"uploadType": "resumable", "part": "snippet,status",
                              "notifySubscribers": "true" if item["notify"] else "false"},
                      headers=_h({"Content-Type": "application/json; charset=UTF-8",
                                  "X-Upload-Content-Length": str(size),
                                  "X-Upload-Content-Type": "video/*"}),
                      json={"snippet": snippet, "status": status})
    _check(r, "YouTube rechazó el vídeo")
    session_url = r.headers["Location"]

    video_id, offset = None, 0
    with open(path, "rb") as f:
        while offset < size:
            f.seek(offset)
            chunk = f.read(CHUNK)
            end = offset + len(chunk) - 1
            try:
                r = requests.put(session_url, data=chunk, timeout=300, headers=_h({
                    "Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{end}/{size}"}))
            except requests.RequestException:
                time.sleep(10)  # corte de red: pregunta a YouTube cuánto recibió y sigue desde ahí
                r = requests.put(session_url, timeout=60,
                                 headers=_h({"Content-Length": "0", "Content-Range": f"bytes */{size}"}))
            if r.status_code in (200, 201):
                video_id = r.json()["id"]
                break
            if r.status_code == 308:
                rng = r.headers.get("Range")
                offset = int(rng.split("-")[1]) + 1 if rng else 0
                progress(f"Subiendo… {offset * 100 // size}%")
                continue
            _check(r, "Error durante la subida")
    if not video_id:
        raise YTError("La subida terminó sin que YouTube devolviera el vídeo.")

    note = ""
    thumb = item.get("thumb_path")
    if thumb and os.path.exists(thumb):
        progress("Subiendo miniatura…")
        mime = "image/png" if thumb.lower().endswith(".png") else "image/jpeg"
        with open(thumb, "rb") as f:
            tr = requests.post(THUMB_URL, params={"videoId": video_id}, data=f.read(),
                               headers=_h({"Content-Type": mime}), timeout=120)
        if tr.status_code >= 400:
            note = " · La miniatura falló: el canal debe estar verificado por teléfono."
    return video_id, ("programado" if "publishAt" in status else "publicado"), note

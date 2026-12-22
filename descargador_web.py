"""minish downloader: descargador personal con interfaz web local, basado en yt-dlp.

Requisitos:
    pip install -U --pre "yt-dlp[default]"
    ffmpeg (y ffprobe) en el PATH -> unir video+audio y convertir a MP3/M4A
    deno (o node) -> recomendado para soporte completo de YouTube

Uso:
    python descargador_web.py      (se abre solo en el navegador)
"""
import json
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import importlib.util
import os
import subprocess
import sys


# Carpeta junto al .exe (o al .py) donde se guardan las herramientas portables.
BASE_DIR = Path(getattr(sys, "frozen", False) and sys.executable or __file__).resolve().parent
TOOLS_DIR = BASE_DIR / "herramientas"
TOOLS_DIR.mkdir(exist_ok=True)


def _ask(texto):
    """Pregunta S/n por consola; si no hay consola (exe por doble clic), devuelve False."""
    try:
        return input(texto).strip().lower() in ("", "s", "si", "y")
    except (EOFError, OSError):
        return False


def _download(url, destino):
    """Descarga un archivo con urllib (sin dependencias extra)."""
    from urllib.request import urlopen
    with urlopen(url, timeout=60) as r, open(destino, "wb") as f:
        shutil.copyfileobj(r, f)


def install_ffmpeg_portable():
    """Descarga ffmpeg/ffprobe portable para Windows.zip en BASE_DIR/herramientas."""
    from zipfile import ZipFile
    print("         Descargando ffmpeg portable (~100 MB)...")
    zip_path = TOOLS_DIR / "ffmpeg.zip"
    try:
        _download("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip", zip_path)
        with ZipFile(zip_path) as z:
            for nombre in z.namelist():
                if nombre.endswith(("bin/ffmpeg.exe", "bin/ffprobe.exe")):
                    with z.open(nombre) as src, open(TOOLS_DIR / Path(nombre).name, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        zip_path.unlink(missing_ok=True)
        print(f"{ok} ffmpeg portable instalado en {TOOLS_DIR}")
    except Exception as e:  # noqa: BLE001
        print(f"{no} No se pudo instalar ffmpeg: {e}")


def install_deno_portable():
    """Descarga Deno portable (zip) en BASE_DIR/herramientas."""
    from zipfile import ZipFile
    print("         Descargando Deno portable...")
    zip_path = TOOLS_DIR / "deno.zip"
    try:
        _download("https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip",
                  zip_path)
        with ZipFile(zip_path) as z, z.open("deno.exe") as src, open(TOOLS_DIR / "deno.exe", "wb") as dst:
            shutil.copyfileobj(src, dst)
        zip_path.unlink(missing_ok=True)
        print(f"{ok} Deno portable instalado en {TOOLS_DIR}")
    except Exception as e:  # noqa: BLE001
        print(f"{no} No se pudo instalar Deno: {e}")


def preflight():
    """Revisa dependencias antes de arrancar; pregunta si faltan y las instala/actualiza."""
    frozen = getattr(sys, "frozen", False)  # True dentro de un .exe de PyInstaller
    ok, no = "  [OK]   ", "  [FALTA]"
    print("Comprobando dependencias...")

    if not frozen:
        v = sys.version_info
        if v < (3, 10):
            raise SystemExit(f"{no} Python {v.major}.{v.minor}: se necesita 3.10 o superior.")
        print(f"{ok} Python {v.major}.{v.minor}.{v.micro}")

        if importlib.util.find_spec("yt_dlp") is None:
            print(f"{no} yt-dlp no está instalado.")
            if _ask("         ¿Instalarlo ahora con pip? [S/n] "):
                try:
                    subprocess.check_call([sys.executable, "-m", "pip", "install", "-U",
                                           "--pre", "yt-dlp[default]"])
                except subprocess.CalledProcessError:
                    raise SystemExit("No se pudo instalar yt-dlp. Usa un entorno virtual o el lanzador iniciar.bat.")
            else:
                raise SystemExit("Sin yt-dlp no se puede continuar.")
        else:
            if _ask("         ¿Actualizar yt-dlp a la última versión? [s/N] "):
                subprocess.run([sys.executable, "-m", "pip", "install", "-U", "--pre",
                                "yt-dlp[default]", "--no-warn-script-location"], check=False)
        print(f"{ok} yt-dlp")
    else:
        print(f"{ok} Python y yt-dlp (incluidos en el ejecutable)")

    # Buscar primero en PATH; si no, usar las copias portables junto al ejecutable.
    for nombre in ("ffmpeg", "ffprobe", "deno"):
        if (TOOLS_DIR / (nombre + (".exe" if sys.platform == "win32" else ""))).exists():
            os.environ["PATH"] = str(TOOLS_DIR) + os.pathsep + os.environ.get("PATH", "")

    if sys.platform == "win32" and shutil.which("winget"):
        print("         (si faltan herramientas, se instalarán portables sin tocar el sistema)")

    missing_ff = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing_ff:
        print(f"{no} {', '.join(missing_ff)} -> sin ellos no se une video+audio ni se convierte a MP3/M4A")
        if sys.platform == "win32" and _ask("         ¿Descargar ffmpeg portable ahora? [S/n] "):
            install_ffmpeg_portable()
    else:
        print(f"{ok} ffmpeg y ffprobe")

    if not any(shutil.which(r) for r in ("deno", "node", "bun", "qjs")):
        print(f"{no} Runtime de JavaScript -> necesario para YouTube")
        if sys.platform == "win32" and _ask("         ¿Descargar Deno portable ahora? [S/n] "):
            install_deno_portable()
    else:
        print(f"{ok} Runtime de JavaScript")
    print()


preflight()

import yt_dlp  # noqa: E402
from yt_dlp.utils import DownloadCancelled, DownloadError  # noqa: E402

HOST, PORT = "127.0.0.1", 8765
H264_SORT = ["vcodec:h264", "lang", "quality", "res", "fps", "hdr:12", "acodec:aac"]

PRESETS = {
    "Video MP4 (mejor calidad)": {
        "format": "bv*+ba/b", "format_sort": H264_SORT, "merge_output_format": "mp4"},
    "Video MP4 hasta 1080p": {
        "format": "bv*[height<=1080]+ba/b[height<=1080]",
        "format_sort": H264_SORT, "merge_output_format": "mp4"},
    "Video MP4 hasta 720p": {
        "format": "bv*[height<=720]+ba/b[height<=720]",
        "format_sort": H264_SORT, "merge_output_format": "mp4"},
    "Solo audio MP3 192 kbps (recomendado USB)": {
        "format": "ba/b",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"},
            {"key": "FFmpegMetadata", "add_metadata": True},
        ]},
    "Solo audio MP3 320 kbps (máxima calidad)": {
        "format": "ba/b",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"},
            {"key": "FFmpegMetadata", "add_metadata": True},
        ]},
    "Solo audio M4A": {
        "format": "ba[ext=m4a]/ba/b",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "m4a"},
            {"key": "FFmpegMetadata", "add_metadata": True},
        ]},
}

LOCK = threading.Lock()
CANCEL = threading.Event()
STATE = {"running": False, "items": [], "log": [], "ffmpeg": bool(shutil.which("ffmpeg"))}


def log(msg):
    with LOCK:
        STATE["log"] = (STATE["log"] + [msg])[-200:]


class Logger:
    def debug(self, m):
        if not m.startswith("[debug]"):
            log(m)

    info = debug

    def warning(self, m):
        log(f"Aviso: {m}")

    def error(self, m):
        log(f"Error: {m}")


def pick_folder(initial=""):
    """Abre un selector de carpeta nativo (Windows) y devuelve la ruta elegida o ''."""
    if sys.platform == "win32":
        initial = (initial or str(Path.home() / "Downloads")).replace("'", "''")
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$f = New-Object System.Windows.Forms.Form;"
            "$f.TopMost = $true;"
            "$f.ShowInTaskbar = $false;"
            "$f.WindowState = 'Minimized';"
            "$f.Show(); $f.Activate() | Out-Null;"
            "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
            "$d.Description = 'Elige la carpeta de destino';"
            "$d.ShowNewFolderButton = $true;"
            f"$d.SelectedPath = '{initial}';"
            "$result = $d.ShowDialog($f);"
            "$f.Dispose();"
            "if ($result -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $d.SelectedPath }"
        )
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", ps],
                capture_output=True, text=True, timeout=300)
            return r.stdout.strip()
        except Exception:
            return ""
    return ""


def run(urls, folder, preset, playlist):
    cur = {"i": 0}

    def hook(d):
        if CANCEL.is_set():
            raise DownloadCancelled()
        with LOCK:
            it = STATE["items"][cur["i"]]
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                it["pct"] = d["downloaded_bytes"] / total * 100 if total else 0
                parts = [f"{it['pct']:.1f}%"]
                if d.get("speed"):
                    parts.append(f"{d['speed'] / 1_048_576:.2f} MiB/s")
                if d.get("eta") is not None:
                    parts.append(f"quedan {d['eta']}s")
                it["text"] = " · ".join(parts)
                title = (d.get("info_dict") or {}).get("title")
                if title:
                    it["title"] = title
            elif d["status"] == "finished":
                it["pct"], it["text"] = 100, "Procesando archivo…"

    opts = {
        "paths": {"home": str(folder)},
        "outtmpl": "%(title)s.%(ext)s",
        "noplaylist": not playlist,
        "windowsfilenames": True,
        "noprogress": True,
        "ignoreerrors": True,  # salta videos no disponibles en playlists en vez de abortar
        "remote_components": ["ejs:github"],  # solver JS para YouTube (requiere deno)
        "progress_hooks": [hook],
        "logger": Logger(),
        **preset,  # el preset puede sobreescribir opciones si hace falta
    }

    def set_item(i, **kw):
        with LOCK:
            STATE["items"][i].update(kw)

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            for i, url in enumerate(urls):
                cur["i"] = i
                set_item(i, status="descargando", text="Iniciando…")
                try:
                    ydl.download([url])
                except DownloadCancelled:
                    pass
                except DownloadError as e:
                    set_item(i, status="error", text=str(e)[:250])
                    continue
                if CANCEL.is_set():
                    for j in range(i, len(urls)):
                        set_item(j, status="cancelado", text="Cancelado")
                    break
                set_item(i, status="listo", pct=100, text="Completado")
    except Exception as e:  # noqa: BLE001
        log(f"Error inesperado: {e}")
    finally:
        with LOCK:
            STATE["running"] = False


PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>minish downloader</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1c2128;--mut:#6b7480;--line:#dde1e6;--acc:#2563eb;--ok:#16a34a;--bad:#dc2626}
@media(prefers-color-scheme:dark){:root{--bg:#14171c;--card:#1d2229;--fg:#e6e9ee;--mut:#98a1ad;--line:#2d343d;--acc:#5b8def;--ok:#4ade80;--bad:#f87171}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:24px 16px}
h1{font-size:20px;margin:0 0 16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:14px}
label{display:block;font-size:13px;color:var(--mut);margin-bottom:4px}
textarea,input[type=text],select{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);font:inherit}
textarea{min-height:110px;resize:vertical}
.row{display:flex;gap:12px;flex-wrap:wrap;margin-top:12px}.row>div{flex:1;min-width:200px}
.chk{display:flex;align-items:center;gap:6px;margin-top:12px}.chk input{width:auto}.chk label{margin:0;color:var(--fg)}
button{padding:8px 16px;border:0;border-radius:6px;font:inherit;cursor:pointer;background:var(--acc);color:#fff}
button.sec{background:transparent;color:var(--fg);border:1px solid var(--line)}button:disabled{opacity:.5;cursor:default}
.warn{background:#fef3c7;color:#78350f;padding:8px 12px;border-radius:6px;font-size:13px;margin-bottom:14px}
.item{padding:10px 0;border-top:1px solid var(--line)}.item:first-child{border-top:0}
.t{font-size:14px;word-break:break-all}.s{font-size:12px;color:var(--mut);margin-top:2px}
.bar{height:6px;background:var(--line);border-radius:3px;margin-top:6px;overflow:hidden}.bar i{display:block;height:100%;background:var(--acc)}
.listo .s{color:var(--ok)}.error .s{color:var(--bad)}
pre{margin:0;max-height:180px;overflow:auto;font-size:12px;color:var(--mut);white-space:pre-wrap}
</style></head><body><main>
<h1>minish downloader</h1>
<div id="warn" class="warn" hidden>No se encontró ffmpeg: sin él no se puede unir video+audio ni convertir a MP3/M4A.</div>
<div class="card">
  <label for="urls">Enlaces (uno por línea)</label>
  <textarea id="urls" placeholder="https://..."></textarea>
  <div class="row">
    <div><label for="preset">Formato</label><select id="preset"></select></div>
    <div><label for="folder">Carpeta de destino</label>
      <div style="display:flex;gap:8px">
        <input type="text" id="folder" value="__FOLDER__" style="flex:1" placeholder="Ej: E:\\Musica">
        <button id="pick" class="sec" type="button">Elegir carpeta</button>
      </div>
    </div>
  </div>
  <div class="chk"><input type="checkbox" id="playlist"><label for="playlist">Descargar listas de reproducción completas</label></div>
  <div class="row" style="margin-top:16px;flex:none"><button id="go">Descargar</button><button id="cancel" class="sec" disabled>Cancelar</button></div>
</div>
<div class="card" id="qcard" hidden><div id="items"></div></div>
<div class="card"><label>Registro</label><pre id="log"></pre></div>
</main>
<script>
const $=id=>document.getElementById(id);
for(const p of __PRESETS__){const o=document.createElement('option');o.textContent=p;o.selected=p.includes('(recomendado');$('preset').appendChild(o);}
const post=(path,body)=>fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}).then(r=>r.json());
$('go').onclick=async()=>{
  const urls=$('urls').value.split('\\n').map(s=>s.trim()).filter(Boolean);
  if(!urls.length){alert('Pega al menos un enlace.');return;}
  const r=await post('/api/download',{urls,preset:$('preset').value,folder:$('folder').value,playlist:$('playlist').checked});
  if(r.error)alert(r.error);
};
$('cancel').onclick=()=>post('/api/cancel');
$('pick').onclick=async()=>{
  $('pick').disabled=true;
  try{
    const r=await post('/api/pick-folder',{current:$('folder').value});
    if(r.folder)$('folder').value=r.folder;
  }finally{$('pick').disabled=false;}
};
function render(s){
  $('warn').hidden=s.ffmpeg;
  $('go').disabled=s.running;$('cancel').disabled=!s.running;
  $('qcard').hidden=!s.items.length;
  const box=$('items');box.textContent='';
  for(const it of s.items){
    const d=document.createElement('div');d.className='item '+it.status;
    const t=document.createElement('div');t.className='t';t.textContent=it.title||it.url;
    const st=document.createElement('div');st.className='s';st.textContent=it.text||it.status;
    const b=document.createElement('div');b.className='bar';const i=document.createElement('i');i.style.width=(it.pct||0)+'%';b.appendChild(i);
    d.append(t,st,b);box.appendChild(d);
  }
  const l=$('log');const atEnd=l.scrollTop+l.clientHeight>=l.scrollHeight-20;
  l.textContent=s.log.join('\\n');if(atEnd)l.scrollTop=l.scrollHeight;
}
async function tick(){
  try{render(await (await fetch('/api/status')).json());}catch(e){}
  setTimeout(tick,800);
}
tick();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj))

    def _trusted(self):
        # Evita que otras webs abiertas en tu navegador usen este servidor local.
        ok_hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        if self.headers.get("Host", "") not in ok_hosts:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in {f"http://{h}" for h in ok_hosts}

    def do_GET(self):
        if not self._trusted():
            return self._json({"error": "No autorizado"}, 403)
        if self.path == "/":
            page = (PAGE.replace("__PRESETS__", json.dumps(list(PRESETS)))
                        .replace("__FOLDER__", str(Path.home() / "Downloads")))
            return self._send(200, page, "text/html; charset=utf-8")
        if self.path == "/api/status":
            with LOCK:
                return self._json(STATE)
        self._json({"error": "No encontrado"}, 404)

    def do_POST(self):
        if not self._trusted() or "application/json" not in self.headers.get("Content-Type", ""):
            return self._json({"error": "No autorizado"}, 403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "Solicitud inválida"}, 400)

        if self.path == "/api/cancel":
            CANCEL.set()
            return self._json({"ok": True})

        if self.path == "/api/pick-folder":
            return self._json({"folder": pick_folder(body.get("current", ""))})

        if self.path == "/api/download":
            urls = [u.strip() for u in body.get("urls", []) if str(u).strip()]
            preset = PRESETS.get(body.get("preset"))
            if not urls or preset is None:
                return self._json({"error": "Faltan enlaces o formato válido."}, 400)
            try:
                folder = Path(str(body.get("folder", "")).strip() or ".").expanduser()
                folder.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                return self._json({"error": f"Carpeta no válida: {e}"}, 400)
            with LOCK:
                if STATE["running"]:
                    return self._json({"error": "Ya hay una descarga en curso."}, 409)
                STATE["running"] = True
                STATE["items"] = [{"url": u, "title": "", "status": "pendiente",
                                   "pct": 0, "text": "En cola"} for u in urls]
            CANCEL.clear()
            threading.Thread(target=run, args=(urls, folder, preset,
                                                bool(body.get("playlist"))),
                             daemon=True).start()
            return self._json({"ok": True})

        self._json({"error": "No encontrado"}, 404)


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        raise SystemExit(f"El puerto {PORT} está ocupado. Cambia PORT en el archivo.")
    url = f"http://{HOST}:{PORT}"
    print(f"minish downloader activo en {url}  (Ctrl+C para cerrar)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")

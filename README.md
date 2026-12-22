# minish downloader

Descargador personal con interfaz web local, basado en [yt-dlp](https://github.com/yt-dlp/yt-dlp).

## Qué hace
- Descarga video (MP4) o solo audio (MP3/M4A) pegando enlaces.
- Pensado para bajar música a un pendrive.
- Al abrir revisa dependencias (ffmpeg, Deno) y ofrece instalarlas/descargarlas.

## Uso (con Python)
```bat
iniciar.bat
```

Requisitos: Python 3.10+, ffmpeg, y Deno recomendado para YouTube.

## Compilar a .exe (Windows)
```bat
compilar.bat
```
Genera `minish_downloader.exe` (incluye Python y yt-dlp). ffmpeg/Deno se descargan al lado del exe si faltan.

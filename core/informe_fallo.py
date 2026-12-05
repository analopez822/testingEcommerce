"""
Informe detallado de cada test que falla, guardado como un "log" en reports/fallos/:

    reports/fallos/<test>_<fecha>_<paso>/
        informe.html     <- abrelo: error, capturas, URL, consola y red, traceback
        captura-1.png    <- una captura de pagina completa por cada ventana abierta (cliente, admin...)
        pagina-1.html    <- el HTML de esa ventana en el momento del fallo (para revisar selectores)
        error.txt        <- el traceback completo
        informe.json     <- lo mismo en datos (el banco de pruebas lo usa para enlazarlo)

<paso> es el numero de paso del banco de pruebas, o "terminal" si se lanzo desde run.py.
Lo llama conftest.py; si algo sale mal aqui, se avisa por consola pero el test nunca se rompe por ello.
"""
import html
import json
import os
import re
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from core.config import RAIZ

DIR_FALLOS = RAIZ / "reports" / "fallos"


def nombre_carpeta(nombre_test: str, momento: datetime, paso: str) -> str:
    limpio = re.sub(r"[^\w\-]+", "-", nombre_test).strip("-")[:80] or "test"
    return f"{limpio}_{momento:%Y-%m-%d_%H-%M-%S}_{paso}"


def _carpeta_libre(nombre: str) -> Path:
    carpeta, n = DIR_FALLOS / nombre, 2
    while carpeta.exists():          # el mismo test fallando dos veces en el mismo segundo (reintento)
        carpeta, n = DIR_FALLOS / f"{nombre}-{n}", n + 1
    carpeta.mkdir(parents=True)
    return carpeta


def _ventanas(page) -> List:
    """Todas las paginas abiertas: primero la del test y despues las de nueva_sesion() (incognito, admin...)."""
    try:
        navegador = page.context.browser
        contextos = navegador.contexts if navegador else [page.context]
        otras = [p for c in contextos for p in c.pages if p is not page and not p.is_closed()]
    except Exception:
        otras = []
    return ([] if page.is_closed() else [page]) + otras


def _mensaje_corto(report) -> str:
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
    if crash is not None and crash.message:
        return crash.message
    lineas = [l for l in str(report.longrepr or "").splitlines() if l.strip()]
    return lineas[-1] if lineas else "Error sin mensaje"


def guardar_fallo(item, report, registro: Optional[dict] = None) -> Optional[Path]:
    try:
        return _guardar(item, report, registro or {})
    except Exception:
        print(f"[AVISO] No se pudo guardar el informe del fallo: {traceback.format_exc(limit=2)}")
        return None


def _guardar(item, report, registro: dict) -> Path:
    momento = datetime.now()
    paso = f"paso-{os.environ['BANCO_PASO']}" if os.environ.get("BANCO_PASO") else "terminal"
    carpeta = _carpeta_libre(nombre_carpeta(item.name, momento, paso))

    ventanas = []
    page = item.funcargs.get("page")
    for i, ventana in enumerate(_ventanas(page) if page is not None else [], 1):
        datos = {"numero": i, "url": "", "titulo": "", "captura": None, "html": None}
        try:
            datos["url"], datos["titulo"] = ventana.url, ventana.title()
            ventana.screenshot(path=str(carpeta / f"captura-{i}.png"), full_page=True, timeout=10_000)
            datos["captura"] = f"captura-{i}.png"
            (carpeta / f"pagina-{i}.html").write_text(ventana.content(), encoding="utf-8")
            datos["html"] = f"pagina-{i}.html"
        except Exception as exc:          # una ventana cerrada o colgada no impide guardar el resto
            datos["error"] = str(exc).splitlines()[0]
        ventanas.append(datos)

    traza = report.longreprtext or ""
    (carpeta / "error.txt").write_text(traza, encoding="utf-8")
    informe = {
        "test": item.name,
        "nodeid": item.nodeid,
        "archivo": str(item.path.relative_to(RAIZ)) if RAIZ in item.path.parents else str(item.path),
        "fase": {"setup": "preparación", "call": "ejecución"}.get(report.when, report.when),
        "fecha": momento.isoformat(timespec="seconds"),
        "duracion": round(report.duration, 2),
        "paso": os.environ.get("BANCO_PASO"),
        "ejecucion": os.environ.get("BANCO_EJECUCION"),
        "intento": os.environ.get("BANCO_INTENTO"),
        "navegador": item.funcargs.get("browser_name"),
        "python": sys.version.split()[0],
        "mensaje": _mensaje_corto(report),
        "ventanas": ventanas,
        "consola": registro.get("consola", [])[-200:],
        "red": registro.get("red", [])[-200:],
    }
    (carpeta / "informe.json").write_text(json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    (carpeta / "informe.html").write_text(_html(informe, traza), encoding="utf-8")
    return carpeta


def _html(i: dict, traza: str) -> str:
    e = html.escape
    fila = lambda k, v: f"<tr><th>{e(k)}</th><td>{e(str(v))}</td></tr>" if v not in (None, "") else ""
    capturas = "".join(
        f'<figure><figcaption>Ventana {v["numero"]}: {e(v["titulo"] or "")} <span>{e(v["url"])}</span></figcaption>'
        + (f'<a href="{v["captura"]}"><img src="{v["captura"]}" alt="Captura de la ventana {v["numero"]}"></a>' if v["captura"] else "")
        + (f'<p class="nota">No se pudo capturar: {e(v["error"])}</p>' if v.get("error") else "")
        + (f'<p class="nota"><a href="{v["html"]}">HTML de la página en el momento del fallo</a></p>' if v["html"] else "")
        + "</figure>"
        for v in i["ventanas"]
    ) or '<p class="nota">El test no tenía ninguna ventana de navegador abierta.</p>'
    lista = lambda xs, vacio: ("<ul>" + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul>") if xs else f'<p class="nota">{vacio}</p>'
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Falló: {e(i["test"])}</title>
<style>
  :root {{ --fondo:#F4F5F7; --hoja:#FFF; --tinta:#11151B; --suave:#5B6472; --linea:#DCE0E5; --rojo:#C8372D; color-scheme: light dark; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --fondo:#000; --hoja:#0D0F12; --tinta:#E8EAED; --suave:#8A929C; --linea:#1C2026; --rojo:#FF5F57; }} }}
  body {{ margin:0; background:var(--fondo); color:var(--tinta); font:15px/1.5 "Segoe UI", system-ui, sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:28px 20px 60px; }}
  h1 {{ font-size:22px; margin:0 0 4px; }} h2 {{ font-size:17px; margin:32px 0 10px; }}
  .ruta {{ color:var(--suave); margin:0 0 20px; word-break:break-all; }}
  .error {{ border-left:4px solid var(--rojo); background:var(--hoja); padding:12px 16px; font:14px/1.5 Consolas, ui-monospace, monospace; white-space:pre-wrap; word-break:break-word; }}
  table {{ border-collapse:collapse; background:var(--hoja); border:1px solid var(--linea); }}
  th, td {{ text-align:left; padding:6px 12px; border-bottom:1px solid var(--linea); vertical-align:top; }}
  th {{ color:var(--suave); font-weight:500; white-space:nowrap; }}
  figure {{ margin:0 0 24px; }} figcaption {{ font-weight:600; margin-bottom:6px; }} figcaption span {{ color:var(--suave); font-weight:400; word-break:break-all; }}
  img {{ max-width:100%; border:1px solid var(--linea); border-radius:6px; }}
  pre {{ background:var(--hoja); border:1px solid var(--linea); border-radius:6px; padding:12px; overflow:auto; font-size:13px; }}
  ul {{ font:13px/1.5 Consolas, ui-monospace, monospace; padding-left:20px; word-break:break-all; }}
  .nota {{ color:var(--suave); }} a {{ color:inherit; }}
</style></head><body><main>
<h1>Falló: {e(i["test"])}</h1>
<p class="ruta">{e(i["nodeid"])}</p>
<div class="error">{e(i["mensaje"])}</div>
<h2>Datos</h2>
<table>{fila("Fecha", i["fecha"])}{fila("Paso del banco", i["paso"] or "terminal")}{fila("Intento", i["intento"])}
{fila("Falló durante", i["fase"])}{fila("Duración", f'{i["duracion"]} s')}{fila("Navegador", i["navegador"])}
{fila("Archivo", i["archivo"])}{fila("Python", i["python"])}</table>
<h2>Capturas en el momento del fallo</h2>{capturas}
<h2>Consola del navegador</h2>{lista(i["consola"], "Sin mensajes de consola.")}
<h2>Peticiones fallidas o con error (4xx/5xx)</h2>{lista(i["red"], "Ninguna petición falló.")}
<h2>Traza completa</h2><pre>{e(traza)}</pre>
</main></body></html>"""

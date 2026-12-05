"""
Motor del banco de pruebas: ejecuta un plan de pasos (tests de pytest) en cadena o en paralelo,
con un plan B por paso si falla (reintentar o ejecutar una alternativa).

Cada intento es un proceso de pytest nuevo, con su propia carpeta de reportes y artefactos en
reports/ui/<ejecucion>/: asi dos pasos en paralelo no se pisan (pytest-playwright borra su carpeta
de salida al arrancar) y los cambios en el codigo se ven sin reiniciar nada.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import run
from core import config, entrada
from core.informe_fallo import DIR_FALLOS

DIR_EJECUCIONES = run.DIRECTORIO_REPORTES / "ui"
DIR_CADENAS = run.RAIZ / "cadenas"
DIR_CARGA = run.RAIZ / "carga"

# shortcut: estas descripciones repiten los numeros de carga/lib/perfiles.js; si cambias uno, cambia el otro
PERFILES = {
    "humo": "Humo: 1 usuario durante 30 s (comprueba que todo funciona)",
    "carga": "Carga: 20 usuarios durante 2 min (tráfico normal)",
    "estres": "Estrés: sube hasta 100 usuarios en 4 min 30 s",
    "pico": "Pico: de 5 a 200 usuarios de golpe, 1 min",
}
PERFILES_PESADOS = ("carga", "estres", "pico")


def es_k6(objetivo: str) -> bool:
    return objetivo.startswith("carga/")


def resolver(objetivo: str) -> Optional[str]:
    """Normaliza un objetivo: un test de tests/ (pytest) o un script de carga/*.js (k6). None si no es valido."""
    if not es_k6(objetivo):
        return run.resolver_objetivo(objetivo)
    ruta = (run.RAIZ / objetivo).resolve()
    carga = DIR_CARGA.resolve()
    if ruta.suffix != ".js" or not ruta.is_file() or ruta.parent != carga:   # carga/lib/ son ayudas, no pruebas
        return None
    return ruta.relative_to(run.RAIZ).as_posix()


def api_es_local() -> bool:
    return urlparse(config.API_URL).hostname in ("localhost", "127.0.0.1", "::1")


def ruta_k6() -> Optional[str]:
    """El ejecutable de k6: en el PATH o donde lo deja el instalador de Windows (una terminal vieja no ve el PATH nuevo)."""
    instalado = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "k6" / "k6.exe"
    return shutil.which("k6") or (str(instalado) if instalado.exists() else None)


def listar_scripts_carga() -> List[dict]:
    scripts = []
    for ruta in sorted(DIR_CARGA.glob("*.js")) if DIR_CARGA.exists() else []:
        primera = ruta.read_text(encoding="utf-8").splitlines()[:1]
        descripcion = primera[0].lstrip("/ ").strip() if primera and primera[0].startswith("//") else ""
        scripts.append({"nombre": ruta.name, "ruta": ruta.relative_to(run.RAIZ).as_posix(), "descripcion": descripcion})
    return scripts


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

MODOS = ("cadena", "paralelo")
# parar: corta la cadena | continuar: sigue con el siguiente paso | reintentar: repite el mismo test una vez
# alternativa: ejecuta otro test; si ese pasa, la cadena sigue. En paralelo, parar y continuar equivalen a "no hacer nada".
SI_FALLA = ("parar", "continuar", "reintentar", "alternativa")
NAVEGADORES = ("chromium", "firefox", "webkit")
NOMBRE_CADENA = re.compile(r"[\w\- áéíóúñÁÉÍÓÚÑ]{1,60}")


@dataclass
class Opciones:
    headless: bool = False
    slowmo: int = 700
    browser: Optional[str] = None
    debug: bool = False
    simultaneos: int = 3


@dataclass
class Plan:
    modo: str
    pasos: List[dict]       # {"objetivo", "si_falla", "alternativa"}
    opciones: Opciones


def validar_plan(datos: dict) -> Plan:
    """Convierte el JSON que llega de la UI en un Plan. Lanza ValueError con un mensaje para el usuario."""
    if not isinstance(datos, dict):
        raise ValueError("El plan debe ser un objeto JSON.")
    modo = datos.get("modo", "cadena")
    if modo not in MODOS:
        raise ValueError(f"Modo '{modo}' desconocido. Usa 'cadena' o 'paralelo'.")

    pasos_crudos = datos.get("pasos")
    if not isinstance(pasos_crudos, list) or not pasos_crudos:
        raise ValueError("Añade al menos un test al plan.")
    if len(pasos_crudos) > 100:
        raise ValueError("Un plan admite como mucho 100 pasos.")

    pasos = []
    for numero, crudo in enumerate(pasos_crudos, 1):
        if not isinstance(crudo, dict):
            raise ValueError(f"El paso {numero} no es válido.")
        objetivo = resolver(str(crudo.get("objetivo", "")))
        if objetivo is None:
            raise ValueError(f"Paso {numero}: '{crudo.get('objetivo')}' no existe dentro de tests/ ni de carga/.")
        si_falla = crudo.get("si_falla", "parar")
        if si_falla not in SI_FALLA:
            raise ValueError(f"Paso {numero}: 'si falla' debe ser uno de {', '.join(SI_FALLA)}.")
        alternativa = None
        if si_falla == "alternativa":
            alternativa = resolver(str(crudo.get("alternativa") or ""))
            if alternativa is None:
                raise ValueError(f"Paso {numero}: elige un test alternativo que exista dentro de tests/ o carga/.")
        perfil = None
        if es_k6(objetivo) or (alternativa and es_k6(alternativa)):
            perfil = crudo.get("perfil") or "humo"
            if perfil not in PERFILES:
                raise ValueError(f"Paso {numero}: perfil '{perfil}' desconocido. Usa: {', '.join(PERFILES)}.")
            # seguro contra estresar sin querer un servidor que no es el tuyo (staging compartido, produccion...)
            if perfil in PERFILES_PESADOS and not api_es_local() and os.environ.get("PERMITIR_CARGA_REMOTA") != "1":
                raise ValueError(
                    f"Paso {numero}: el perfil '{perfil}' solo se permite contra una API local y API_URL es {config.API_URL}. "
                    "Si de verdad quieres cargar ese servidor, pon PERMITIR_CARGA_REMOTA=1 en el .env."
                )
        pasos.append({"objetivo": objetivo, "si_falla": si_falla, "alternativa": alternativa, "perfil": perfil})

    o = datos.get("opciones") or {}
    browser = o.get("browser") or None
    if browser is not None and browser not in NAVEGADORES:
        raise ValueError(f"Navegador '{browser}' desconocido.")
    try:
        opciones = Opciones(
            headless=bool(o.get("headless", False)),
            slowmo=max(0, min(int(o.get("slowmo", 700)), 5000)),
            browser=browser,
            debug=bool(o.get("debug", False)),
            simultaneos=max(1, min(int(o.get("simultaneos", 3)), 8)),
        )
    except (TypeError, ValueError):
        raise ValueError("Las opciones 'ralentizar' y 'simultáneos' deben ser números.")
    return Plan(modo=modo, pasos=pasos, opciones=opciones)


def leer_junit(ruta: Path) -> List[dict]:
    """Resultado de cada test a partir del XML de pytest (--junitxml)."""
    if not ruta.exists():
        return []
    try:
        arbol = ET.parse(ruta)
    except ET.ParseError:
        return []
    resultados = []
    for caso in arbol.iter("testcase"):
        estado, mensaje = "ok", ""
        for etiqueta, nombre in (("failure", "fallo"), ("error", "error"), ("skipped", "omitido")):
            nodo = caso.find(etiqueta)
            if nodo is not None:
                estado = nombre
                mensaje = (nodo.get("message") or nodo.text or "").strip()[:600]
                break
        resultados.append({
            "nombre": caso.get("name", ""),
            "clase": caso.get("classname", ""),
            "duracion": round(float(caso.get("time") or 0), 2),
            "estado": estado,
            "mensaje": mensaje,
        })
    return resultados


def leer_resumen_k6(ruta: Path) -> Tuple[List[dict], Optional[dict]]:
    """
    Del JSON de k6 (--summary-export) saca: cada umbral como un "test" (paso o no) y las metricas clave.
    En ese JSON, `"p(95)<800": false` significa que el umbral NO se cruzo, es decir, que se cumple.
    """
    if not ruta.exists():
        return [], None
    try:
        m = json.loads(ruta.read_text(encoding="utf-8"))["metrics"]
    except (OSError, ValueError, KeyError):
        return [], None
    umbrales = []
    for nombre, datos in m.items():
        for umbral, cruzado in (datos.get("thresholds") or {}).items():
            estadistica = re.split(r"\s*[<>=!]", umbral, maxsplit=1)[0]
            real = datos.get(estadistica, datos.get("value"))
            umbrales.append({
                "nombre": f"{nombre}: {umbral}", "clase": "umbral k6", "duracion": 0,
                "estado": "fallo" if cruzado else "ok",
                "mensaje": f"Valor real: {round(real, 3) if isinstance(real, (int, float)) else real}" if cruzado else "",
            })
    duracion = m.get("http_req_duration", {})
    metricas = {
        "peticiones": m.get("http_reqs", {}).get("count", 0),
        "por_segundo": round(m.get("http_reqs", {}).get("rate", 0), 1),
        "p95_ms": round(duracion.get("p(95)", 0)),
        "media_ms": round(duracion.get("avg", 0)),
        "max_ms": round(duracion.get("max", 0)),
        "errores_pct": round(m.get("http_req_failed", {}).get("value", 0) * 100, 2),
        "checks_pct": round(m["checks"]["value"] * 100, 1) if "checks" in m else None,
        "usuarios_max": m.get("vus_max", {}).get("max") or m.get("vus_max", {}).get("value"),
    }
    return umbrales, metricas


def informes_de_fallo(ejecucion: str, paso: int, intento: str, desde: float = 0) -> List[dict]:
    """Los informes de reports/fallos/ que dejo un intento concreto (ver core/informe_fallo.py)."""
    encontrados = []
    for ruta in DIR_FALLOS.glob("*/informe.json") if DIR_FALLOS.exists() else []:
        if ruta.stat().st_mtime < desde - 1:        # solo los recientes: no releer todo el historico en cada intento
            continue
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (datos.get("ejecucion"), datos.get("paso"), datos.get("intento")) != (ejecucion, str(paso), intento):
            continue
        carpeta = ruta.parent.name
        encontrados.append({
            "test": datos.get("test"), "mensaje": datos.get("mensaje"), "carpeta": carpeta,
            "informe": f"/fallos/{carpeta}/informe.html",
            "captura": f"/fallos/{carpeta}/captura-1.png" if (ruta.parent / "captura-1.png").exists() else None,
        })
    return sorted(encontrados, key=lambda f: f["carpeta"])


class Ejecucion:
    """Una ejecucion de un plan. Publica eventos (pasos, lineas de log, fin) que la UI lee en vivo."""

    def __init__(self, plan: Plan):
        self.id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self.plan = plan
        self.carpeta = DIR_EJECUCIONES / self.id
        self.estado = "pendiente"
        self.inicio = time.time()
        self.pasos = [
            {"indice": i, **p, "estado": "pendiente", "intentos": [], "duracion": 0.0,
             "pregunta": None, "dashboard_vivo": None}
            for i, p in enumerate(plan.pasos)
        ]
        # shortcut: todos los eventos se guardan en memoria; si una ejecucion genera muchisimo log, limitar o volcar a disco
        self._eventos: List[dict] = []
        self._cond = threading.Condition()
        self._procesos: set = set()
        self._entradas: dict = {}      # indice de paso -> proceso de pytest esperando un dato en su input()
        self._parada = False

    # --- eventos ---
    def _emitir(self, tipo: str, **datos) -> None:
        with self._cond:
            self._eventos.append({"n": len(self._eventos), "tipo": tipo, **datos})
            self._cond.notify_all()

    def eventos_desde(self, n: int, espera: float = 15.0) -> List[dict]:
        """Eventos a partir del numero `n`; si aun no hay, espera hasta `espera` segundos."""
        with self._cond:
            if n >= len(self._eventos) and self.estado in ("pendiente", "ejecutando"):
                self._cond.wait(espera)
            return self._eventos[n:]

    def resumen(self) -> dict:
        return {"id": self.id, "modo": self.plan.modo, "estado": self.estado,
                "pasos": self.pasos, "eventos": len(self._eventos)}

    # --- control ---
    def iniciar(self) -> None:
        self.estado = "ejecutando"
        self._emitir("inicio", ejecucion=self.resumen())
        threading.Thread(target=self._correr, daemon=True).start()

    def parar(self) -> None:
        self._parada = True
        for proceso in list(self._procesos):
            proceso.kill()

    def esperar(self, timeout: float = 600) -> str:
        """Bloquea hasta que termine (usado por los tests del motor)."""
        limite = time.time() + timeout
        with self._cond:
            while self.estado in ("pendiente", "ejecutando") and time.time() < limite:
                self._cond.wait(0.5)
        return self.estado

    # --- ejecucion ---
    def _correr(self) -> None:
        try:
            if self.plan.modo == "cadena":
                for paso in self.pasos:
                    if self._parada:
                        self._marcar(paso, "omitido")
                        continue
                    if not self._correr_paso(paso) and paso["si_falla"] in ("parar", "reintentar", "alternativa"):
                        # sin plan B que funcione, la cadena se corta: el resto no se ejecuta
                        for siguiente in self.pasos[paso["indice"] + 1:]:
                            self._marcar(siguiente, "omitido")
                        break
            else:
                with ThreadPoolExecutor(max_workers=self.plan.opciones.simultaneos) as pool:
                    list(pool.map(self._correr_paso, self.pasos))
            estados = {p["estado"] for p in self.pasos}
            if self._parada:
                final = "parada"
            elif "fallo" in estados:
                final = "fallo"
            else:
                final = "ok"
        except Exception as exc:     # un fallo del motor no debe dejar la UI esperando para siempre
            self._emitir("log", paso=None, texto=f"[ERROR del motor] {exc!r}")
            final = "error"
        with self._cond:
            self.estado = final
        self._emitir("fin", estado=final, duracion=round(time.time() - self.inicio, 1))

    def _marcar(self, paso: dict, estado: str) -> None:
        paso["estado"] = estado
        self._emitir("paso", paso=paso)

    def _correr_paso(self, paso: dict) -> bool:
        if self._parada:
            self._marcar(paso, "omitido")
            return False
        inicio = time.time()
        self._marcar(paso, "ejecutando")
        ok = self._lanzar(paso, paso["objetivo"], "principal")
        recuperado = False
        if not ok and not self._parada:
            if paso["si_falla"] == "reintentar":
                ok = recuperado = self._lanzar(paso, paso["objetivo"], "reintento")
            elif paso["si_falla"] == "alternativa":
                ok = recuperado = self._lanzar(paso, paso["alternativa"], "alternativa")
        paso["duracion"] = round(time.time() - inicio, 1)
        if self._parada and not ok:
            self._marcar(paso, "parado")
        else:
            self._marcar(paso, "recuperado" if recuperado else ("ok" if ok else "fallo"))
        return ok

    def _lanzar(self, paso: dict, objetivo: str, tipo: str) -> bool:
        """Un intento = un proceso de pytest o de k6. Devuelve True si pasaron todos los tests o todos los umbrales."""
        carpeta = self.carpeta / f"paso-{paso['indice'] + 1}-{tipo}"
        carpeta.mkdir(parents=True, exist_ok=True)
        k6 = es_k6(objetivo)
        if k6:
            ejecutable = ruta_k6()
            if ejecutable is None:
                return self._registrar(paso, {
                    "tipo": tipo, "objetivo": objetivo, "codigo": None, "ok": False, "duracion": 0, "tests": [],
                    "reporte": None, "aviso": "k6 no está instalado. Instálalo con: winget install --id GrafanaLabs.k6 -e",
                })
            puerto = puerto_libre()
            informe = carpeta / "dashboard.html"
            comando = [ejecutable, "run", "--no-color", "-q", f"--summary-export={carpeta / 'resumen.json'}", objetivo]
            entorno = {**os.environ, "PERFIL": paso["perfil"] or "humo", "API_URL": config.API_URL,
                       "K6_WEB_DASHBOARD": "true", "K6_WEB_DASHBOARD_PORT": str(puerto), "K6_WEB_DASHBOARD_PERIOD": "2s",
                       "K6_WEB_DASHBOARD_OPEN": "false", "K6_WEB_DASHBOARD_EXPORT": str(informe)}
            paso["dashboard_vivo"] = f"http://127.0.0.1:{puerto}/"     # la raiz redirige a /ui/?endpoint=/ (sin ese parametro no carga)
            self._emitir("paso", paso=paso)
            self._emitir("log", paso=paso["indice"], texto=f"$ k6 run {objetivo}  (perfil {paso['perfil']}, {tipo})")
        else:
            informe = carpeta / "reporte.html"
            comando = [
                sys.executable, "-m", "pytest",
                *run.construir_argumentos([objetivo], self.plan.opciones, reporte=informe),
                f"--junitxml={carpeta / 'resultado.xml'}", f"--output={carpeta / 'artefactos'}",
                "-p", "no:cacheprovider", "--color=no", "-p", "core.entrada",
            ]
            entorno = {**os.environ, "DEBUG_PAUSA": "1" if self.plan.opciones.debug else "0", "BANCO_UI": "1",
                       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                       # para nombrar y enlazar los informes de fallo (core/informe_fallo.py)
                       "BANCO_PASO": str(paso["indice"] + 1), "BANCO_EJECUCION": self.id, "BANCO_INTENTO": tipo}
            self._emitir("log", paso=paso["indice"], texto=f"$ pytest {objetivo}  ({tipo})")
        inicio = time.time()
        # pytest recibe la entrada por una tuberia: input() se responde desde el dialogo de la UI (ver core/entrada.py)
        proceso = subprocess.Popen(
            comando, cwd=run.RAIZ, env=entorno, stdin=subprocess.DEVNULL if k6 else subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )
        self._procesos.add(proceso)
        try:
            for linea in proceso.stdout:
                linea = linea.rstrip("\n")
                if not k6 and entrada.MARCA in linea:
                    # con -v pytest escribe el nombre del test en la misma linea, antes de la marca
                    antes, _, crudo = linea.partition(entrada.MARCA)
                    if antes.strip():
                        self._emitir("log", paso=paso["indice"], texto=antes.rstrip())
                    self._preguntar(paso, proceso, crudo)
                    continue
                self._emitir("log", paso=paso["indice"], texto=linea)
            codigo = proceso.wait()
        finally:
            self._procesos.discard(proceso)
            self._entradas.pop(paso["indice"], None)
            if paso.get("pregunta"):
                paso["pregunta"] = None
                self._emitir("paso", paso=paso)
        intento = {
            "tipo": tipo, "objetivo": objetivo, "codigo": codigo, "ok": codigo == 0,
            "duracion": round(time.time() - inicio, 1),
            "reporte": f"/reportes/{self.id}/{carpeta.name}/{informe.name}" if informe.exists() else None,
        }
        if k6:
            paso["dashboard_vivo"] = None
            intento["tests"], intento["metricas"] = leer_resumen_k6(carpeta / "resumen.json")
            if codigo not in (0, 99):        # 99 = algun umbral no se cumplio; otro codigo = el script no pudo correr
                intento["aviso"] = f"k6 terminó con código {codigo}: revisa la salida (¿la API está levantada?)."
        else:
            intento["tests"] = leer_junit(carpeta / "resultado.xml")
            intento["fallos"] = informes_de_fallo(self.id, paso["indice"] + 1, tipo, desde=inicio)
            if codigo == 5:
                intento["aviso"] = "No se encontró ningún test en ese objetivo."
        return self._registrar(paso, intento)

    # --- datos manuales (input() en un test) ---
    def _preguntar(self, paso: dict, proceso: subprocess.Popen, crudo: str) -> None:
        try:
            datos = json.loads(crudo)
        except ValueError:
            datos = {}
        mensaje = str(datos.get("mensaje") or "El test necesita un dato para seguir.")
        with self._cond:
            paso["pregunta"] = {"id": datos.get("id", 0), "mensaje": mensaje}
            self._entradas[paso["indice"]] = proceso
        self._emitir("paso", paso=paso)
        self._emitir("log", paso=paso["indice"], texto=f"[ESPERANDO] {mensaje}")

    def responder(self, indice: int, id_pregunta: int, texto: Optional[str]) -> None:
        """Manda al test lo que el usuario escribio (o cancela con texto=None: el input() del test lanza EOFError)."""
        with self._cond:
            if not 0 <= indice < len(self.pasos):
                raise ValueError("Ese paso no existe.")
            paso = self.pasos[indice]
            pregunta, proceso = paso.get("pregunta"), self._entradas.get(indice)
            if not pregunta or pregunta["id"] != id_pregunta or proceso is None:
                raise ValueError("Ese test ya no está esperando un dato.")
            paso["pregunta"] = None
        try:
            if texto is None:
                proceso.stdin.close()
            else:
                proceso.stdin.write(texto.replace("\r", " ").replace("\n", " ")[:500] + "\n")
                proceso.stdin.flush()
        except (OSError, ValueError):
            pass        # el test termino justo antes de que llegara la respuesta
        # la respuesta no se escribe en el registro: puede ser un codigo de verificacion
        self._emitir("log", paso=indice, texto="[CANCELADO] No se envió el dato; el test fallará." if texto is None
                     else "[DATO ENVIADO] El test sigue.")
        self._emitir("paso", paso=paso)

    def _registrar(self, paso: dict, intento: dict) -> bool:
        paso["intentos"].append(intento)
        self._emitir("intento", paso=paso["indice"], intento=intento)
        return intento["ok"]


# --- cadenas guardadas ---
def listar_cadenas() -> List[dict]:
    if not DIR_CADENAS.exists():
        return []
    cadenas = []
    for ruta in sorted(DIR_CADENAS.glob("*.json")):
        try:
            cadenas.append(json.loads(ruta.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue    # un archivo roto no debe impedir ver los demas
    return cadenas


def guardar_cadena(datos: dict) -> dict:
    nombre = str(datos.get("nombre", "")).strip()
    if not NOMBRE_CADENA.fullmatch(nombre):
        raise ValueError("Ponle un nombre de 1 a 60 caracteres (letras, números, espacios, - o _).")
    plan = validar_plan(datos)
    cadena = {
        "nombre": nombre, "modo": plan.modo, "pasos": plan.pasos,
        "opciones": {"headless": plan.opciones.headless, "slowmo": plan.opciones.slowmo,
                     "browser": plan.opciones.browser, "debug": plan.opciones.debug,
                     "simultaneos": plan.opciones.simultaneos},
    }
    DIR_CADENAS.mkdir(exist_ok=True)
    (DIR_CADENAS / f"{nombre}.json").write_text(json.dumps(cadena, indent=2, ensure_ascii=False), encoding="utf-8")
    return cadena

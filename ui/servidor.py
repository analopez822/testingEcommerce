"""
Servidor local del banco de pruebas (solo libreria estandar). Se arranca con:  python run.py --ui

Solo escucha en 127.0.0.1 y rechaza peticiones cuyo Host/Origin no sea el propio banco:
una web cualquiera abierta en tu navegador no puede lanzar tests contra tu maquina.
"""
import json
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import run
from ui import motor

DIR_UI = Path(__file__).resolve().parent
_ejecuciones: dict = {}
_bloqueo = threading.Lock()


def arbol_pruebas() -> dict:
    """El arbol de tests/ en JSON (el mismo descubrimiento que usa el menu de terminal)."""
    def carpeta(c: run.CarpetaPruebas) -> dict:
        return {
            "nombre": c.ruta.name, "ruta": run.ruta_relativa(c.ruta),
            "carpetas": [carpeta(s) for s in c.subcarpetas],
            "archivos": [{
                "nombre": a.ruta.name, "ruta": run.ruta_relativa(a.ruta), "error": a.error,
                "pruebas": [{"nombre": p, "ruta": f"{run.ruta_relativa(a.ruta)}::{p}"} for p in a.pruebas],
            } for a in c.archivos],
        }
    raiz = run.descubrir_pruebas()
    return carpeta(raiz) if raiz else {"nombre": "tests", "ruta": "tests", "carpetas": [], "archivos": []}


class Manejador(BaseHTTPRequestHandler):
    server_version = "BancoPruebas"

    # --- seguridad ---
    def _permitido(self) -> bool:
        puerto = self.server.server_address[1]
        validos = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
        if self.headers.get("Host") not in validos:           # evita DNS rebinding
            return False
        origen = self.headers.get("Origin")
        if origen is not None and urlparse(origen).netloc not in validos:   # evita peticiones desde otras webs
            return False
        return True

    # --- respuestas ---
    def _json(self, datos, codigo: int = 200) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _error(self, codigo: int, mensaje: str) -> None:
        self._json({"error": mensaje}, codigo)

    def _archivo(self, ruta: Path, aislado: bool = False) -> None:
        cuerpo = ruta.read_bytes()
        tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8" if tipo.startswith("text/") else tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        if aislado:
            self.send_header("Content-Security-Policy", "sandbox")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _leer_json(self):
        largo = int(self.headers.get("Content-Length") or 0)
        if largo > 1_000_000:
            raise ValueError("Petición demasiado grande.")
        try:
            return json.loads(self.rfile.read(largo) or b"{}")
        except json.JSONDecodeError:
            raise ValueError("El cuerpo de la petición no es JSON válido.")

    def log_message(self, formato, *args):   # sin una linea por peticion en la terminal (el SSE haria mucho ruido)
        pass

    # --- rutas ---
    def do_GET(self):
        if not self._permitido():
            return self._error(403, "Origen no permitido.")
        url = urlparse(self.path)
        partes = [p for p in url.path.split("/") if p]

        if url.path in ("/", "/index.html"):
            return self._archivo(DIR_UI / "index.html")
        if url.path == "/api/pruebas":
            return self._json(arbol_pruebas())
        if url.path == "/api/cadenas":
            return self._json(motor.listar_cadenas())
        if url.path == "/api/carga":
            return self._json({
                "scripts": motor.listar_scripts_carga(), "perfiles": motor.PERFILES,
                "pesados": list(motor.PERFILES_PESADOS), "api": motor.config.API_URL,
                "api_local": motor.api_es_local(), "k6_instalado": motor.ruta_k6() is not None,
            })
        if partes[:2] == ["api", "ejecuciones"] and len(partes) >= 3:
            ejecucion = _ejecuciones.get(partes[2])
            if ejecucion is None:
                return self._error(404, "Esa ejecución no existe (¿se reinició el banco de pruebas?).")
            if len(partes) == 3:
                return self._json(ejecucion.resumen())
            if partes[3] == "eventos":
                desde = (parse_qs(url.query).get("desde") or ["0"])[0]
                return self._eventos(ejecucion, int(desde) if desde.isdigit() else 0)
        if partes[:1] == ["reportes"] and len(partes) >= 2:
            ruta = (motor.DIR_EJECUCIONES / "/".join(partes[1:])).resolve()
            if motor.DIR_EJECUCIONES.resolve() in ruta.parents and ruta.is_file():
                return self._archivo(ruta)
        if partes[:1] == ["fallos"] and len(partes) >= 2:
            ruta = (motor.DIR_FALLOS / "/".join(partes[1:])).resolve()
            if motor.DIR_FALLOS.resolve() in ruta.parents and ruta.is_file():
                # pagina-N.html es el HTML de la tienda: se sirve aislado y sin scripts para que no corra dentro del banco
                return self._archivo(ruta, aislado=ruta.name.startswith("pagina-"))
        return self._error(404, "No encontrado.")

    def do_POST(self):
        if not self._permitido():
            return self._error(403, "Origen no permitido.")
        partes = [p for p in urlparse(self.path).path.split("/") if p]
        try:
            if partes == ["api", "ejecuciones"]:
                ejecucion = motor.Ejecucion(motor.validar_plan(self._leer_json()))
                with _bloqueo:
                    _ejecuciones[ejecucion.id] = ejecucion
                ejecucion.iniciar()
                return self._json(ejecucion.resumen(), 201)
            if partes[:2] == ["api", "ejecuciones"] and len(partes) == 4 and partes[3] == "parar":
                ejecucion = _ejecuciones.get(partes[2])
                if ejecucion is None:
                    return self._error(404, "Esa ejecución no existe.")
                ejecucion.parar()
                return self._json({"ok": True})
            if partes[:2] == ["api", "ejecuciones"] and len(partes) == 4 and partes[3] == "respuesta":
                ejecucion = _ejecuciones.get(partes[2])
                if ejecucion is None:
                    return self._error(404, "Esa ejecución no existe.")
                datos = self._leer_json()
                texto = datos.get("texto")
                if not isinstance(datos.get("paso"), int) or not isinstance(datos.get("pregunta"), int) \
                        or (texto is not None and not isinstance(texto, str)):
                    raise ValueError("Respuesta no válida.")
                ejecucion.responder(datos["paso"], datos["pregunta"], texto)
                return self._json({"ok": True})
            if partes == ["api", "cadenas"]:
                return self._json(motor.guardar_cadena(self._leer_json()), 201)
        except ValueError as exc:
            return self._error(400, str(exc))
        return self._error(404, "No encontrado.")

    def _eventos(self, ejecucion: motor.Ejecucion, desde: int) -> None:
        """Server-Sent Events: la UI recibe cada linea de log y cada cambio de estado al momento."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        n = desde
        try:
            while True:
                eventos = ejecucion.eventos_desde(n)
                for evento in eventos:
                    self.wfile.write(f"id: {evento['n']}\ndata: {json.dumps(evento, ensure_ascii=False)}\n\n".encode("utf-8"))
                    n = evento["n"] + 1
                if not eventos:
                    self.wfile.write(b": sigo aqui\n\n")      # latido para que la conexion no se corte
                self.wfile.flush()
                if any(e["tipo"] == "fin" for e in eventos):
                    return
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return      # la pestaña se cerro: la ejecucion sigue en segundo plano


def arrancar(puerto: int = 8765, abrir_navegador: bool = True) -> None:
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    except OSError:
        raise SystemExit(f"[ERROR] El puerto {puerto} está ocupado. ¿Ya tienes el banco abierto? Prueba con --puerto 8766.")
    servidor.daemon_threads = True
    url = f"http://127.0.0.1:{puerto}/"
    print(f"[INFO] Banco de pruebas en {url}  (Ctrl+C para cerrarlo)")
    if abrir_navegador:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Banco de pruebas cerrado.")
        for ejecucion in list(_ejecuciones.values()):
            ejecucion.parar()

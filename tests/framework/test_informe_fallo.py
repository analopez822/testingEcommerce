"""
Pruebas del informe de fallos (core/informe_fallo.py + conftest.py): lanza un pytest real con tests que fallan
a proposito y comprueba la carpeta que deja en reports/fallos/. No necesita la tienda.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
import http.client
from datetime import datetime
from http.server import ThreadingHTTPServer

import pytest

from core.config import RAIZ
from core.informe_fallo import DIR_FALLOS, nombre_carpeta
from ui import motor, servidor

CASOS = '''
def test_falla_con_navegador(page):
    page.set_content("<h1>Tienda</h1><script>console.error('fallo de prueba en consola')</script>")
    admin = page.context.browser.new_context().new_page()
    admin.set_content("<h1>Ventana del admin</h1>")
    assert page.title() == "no es esto", "el titulo no coincide"

def test_pasa(page):
    page.set_content("<p>ok</p>")

def test_falla_sin_navegador():
    assert 1 == 2, "uno no es dos"
'''


@pytest.fixture(scope="module")
def ejecucion():
    """Ejecuta los casos una vez (como si fuera el paso 7 del banco) y devuelve los informes que dejaron."""
    archivo = RAIZ / "tests" / "framework" / f"test_casos_informe_{uuid.uuid4().hex[:6]}.py"
    archivo.write_text(CASOS, encoding="utf-8")
    id_ejecucion = f"prueba-{uuid.uuid4().hex[:8]}"
    entorno = {**os.environ, "BANCO_PASO": "7", "BANCO_EJECUCION": id_ejecucion, "BANCO_INTENTO": "principal", "PYTHONUTF8": "1"}
    try:
        salida = subprocess.run([sys.executable, "-m", "pytest", str(archivo), "-q", "-p", "no:cacheprovider"],
                                cwd=RAIZ, env=entorno, capture_output=True, text=True, encoding="utf-8", timeout=180)
    finally:
        archivo.unlink(missing_ok=True)
    carpetas = [p.parent for p in DIR_FALLOS.glob("*/informe.json")
                if json.loads(p.read_text(encoding="utf-8")).get("ejecucion") == id_ejecucion]
    yield {"id": id_ejecucion, "salida": salida.stdout, "carpetas": {c.name.rsplit("_", 3)[0]: c for c in carpetas}}   # sin fecha, hora ni paso
    for carpeta in carpetas:
        shutil.rmtree(carpeta, ignore_errors=True)


def test_una_carpeta_por_test_fallido(ejecucion):
    assert sorted(ejecucion["carpetas"]) == ["test_falla_con_navegador-chromium", "test_falla_sin_navegador"]
    assert "[FALLO] Informe guardado en reports/fallos/" in ejecucion["salida"]


def test_nombre_test_fecha_paso(ejecucion):
    nombre = ejecucion["carpetas"]["test_falla_con_navegador-chromium"].name
    _, fecha, hora, paso = nombre.rsplit("_", 3)
    assert nombre.startswith("test_falla_con_navegador-chromium_") and paso == "paso-7"
    datetime.strptime(f"{fecha}_{hora}", "%Y-%m-%d_%H-%M-%S")


def test_captura_de_cada_ventana_html_y_traza(ejecucion):
    carpeta = ejecucion["carpetas"]["test_falla_con_navegador-chromium"]
    for captura in ("captura-1.png", "captura-2.png"):         # la del cliente y la del "admin"
        assert (carpeta / captura).read_bytes().startswith(b"\x89PNG")
    # la ventana del test va primero; despues la que abrio el propio test (el "admin")
    assert "Tienda" in (carpeta / "pagina-1.html").read_text(encoding="utf-8")
    assert "Ventana del admin" in (carpeta / "pagina-2.html").read_text(encoding="utf-8")
    assert "el titulo no coincide" in (carpeta / "error.txt").read_text(encoding="utf-8")


def test_informe_con_mensaje_consola_y_capturas(ejecucion):
    carpeta = ejecucion["carpetas"]["test_falla_con_navegador-chromium"]
    datos = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    assert "el titulo no coincide" in datos["mensaje"] and datos["paso"] == "7" and datos["fase"] == "ejecución"
    assert any("fallo de prueba en consola" in linea for linea in datos["consola"])
    pagina = (carpeta / "informe.html").read_text(encoding="utf-8")
    assert "el titulo no coincide" in pagina and 'src="captura-1.png"' in pagina and 'src="captura-2.png"' in pagina


def test_fallo_sin_navegador_tambien_deja_informe(ejecucion):
    carpeta = ejecucion["carpetas"]["test_falla_sin_navegador"]
    datos = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    assert datos["ventanas"] == [] and "uno no es dos" in datos["mensaje"]
    assert "ninguna ventana de navegador" in (carpeta / "informe.html").read_text(encoding="utf-8")


def test_el_banco_encuentra_los_informes_de_su_intento(ejecucion):
    fallos = motor.informes_de_fallo(ejecucion["id"], 7, "principal")
    assert {f["test"] for f in fallos} == {"test_falla_con_navegador[chromium]", "test_falla_sin_navegador"}
    con_captura = next(f for f in fallos if f["captura"])
    assert con_captura["informe"].startswith("/fallos/") and con_captura["informe"].endswith("/informe.html")
    assert motor.informes_de_fallo(ejecucion["id"], 8, "principal") == []


def test_servidor_sirve_el_informe_y_aisla_el_html_de_la_tienda(ejecucion):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        carpeta = ejecucion["carpetas"]["test_falla_con_navegador-chromium"].name
        # (ruta, estado, cabecera CSP esperada): solo pagina-N.html (el HTML de la tienda) va aislado y sin scripts
        for ruta, esperado, csp in ((f"/fallos/{carpeta}/informe.html", 200, None),
                                    (f"/fallos/{carpeta}/captura-1.png", 200, None),
                                    (f"/fallos/{carpeta}/pagina-1.html", 200, "sandbox"),
                                    ("/fallos/../../.env", 404, None)):
            conexion = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            conexion.request("GET", ruta)
            respuesta = conexion.getresponse()
            respuesta.read()
            assert respuesta.status == esperado, ruta
            assert respuesta.getheader("Content-Security-Policy") == csp, ruta
    finally:
        srv.shutdown()


def test_nombre_desde_la_terminal():
    assert nombre_carpeta("test_login[chromium]", datetime(2026, 12, 5, 9, 3, 7), "terminal") == \
        "test_login-chromium_2026-12-05_09-03-07_terminal"

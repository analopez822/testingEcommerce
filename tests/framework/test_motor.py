"""
Pruebas del motor del banco de pruebas (ui/motor.py) y de la seguridad de su servidor.
Lanzan procesos de pytest reales contra tests de mentira creados en una carpeta temporal,
asi que no necesitan la tienda ni el navegador.
"""
import http.client
import json
import shutil
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

import run
from ui import motor, servidor


@pytest.fixture
def casos(tmp_path, monkeypatch):
    """Crea tests de mentira y deja que el motor los acepte como si estuvieran en tests/."""
    (tmp_path / "test_casos.py").write_text(
        "import time, pathlib\n"
        "def test_pasa(): pass\n"
        "def test_falla(): assert False, 'fallo a proposito'\n"
        "def test_lento(): time.sleep(1.5)\n"
        "def test_eterno(): time.sleep(60)\n"
        "def test_a_la_segunda(tmp_path_factory):\n"
        f"    marca = pathlib.Path(r'{tmp_path}') / 'ya_fallo'\n"
        "    if not marca.exists():\n"
        "        marca.write_text('x'); assert False, 'primera vez'\n",
        encoding="utf-8",
    )
    archivo = (tmp_path / "test_casos.py").as_posix()
    monkeypatch.setattr(run, "resolver_objetivo", lambda o: o if o.startswith(archivo) else None)
    creadas = []
    yield lambda nombre: f"{archivo}::{nombre}", creadas
    for ejecucion in creadas:
        shutil.rmtree(ejecucion.carpeta, ignore_errors=True)


def ejecutar(casos, modo, pasos, **opciones):
    objetivo, creadas = casos
    plan = motor.validar_plan({
        "modo": modo,
        "pasos": [{"objetivo": objetivo(p[0]), "si_falla": p[1],
                   "alternativa": objetivo(p[2]) if len(p) > 2 else None} for p in pasos],
        "opciones": {"headless": True, **opciones},
    })
    ejecucion = motor.Ejecucion(plan)
    creadas.append(ejecucion)
    ejecucion.iniciar()
    ejecucion.esperar(timeout=120)
    return ejecucion


def estados(ejecucion):
    return [p["estado"] for p in ejecucion.pasos]


class TestCadena:
    def test_parar_corta_el_resto(self, casos):
        e = ejecutar(casos, "cadena", [("test_pasa", "parar"), ("test_falla", "parar"), ("test_pasa", "parar")])
        assert estados(e) == ["ok", "fallo", "omitido"] and e.estado == "fallo"

    def test_continuar_sigue_con_el_siguiente(self, casos):
        e = ejecutar(casos, "cadena", [("test_falla", "continuar"), ("test_pasa", "parar")])
        assert estados(e) == ["fallo", "ok"] and e.estado == "fallo"

    def test_alternativa_que_pasa_salva_la_cadena(self, casos):
        e = ejecutar(casos, "cadena", [("test_falla", "alternativa", "test_pasa"), ("test_pasa", "parar")])
        assert estados(e) == ["recuperado", "ok"] and e.estado == "ok"
        assert [i["tipo"] for i in e.pasos[0]["intentos"]] == ["principal", "alternativa"]

    def test_alternativa_que_tambien_falla_corta(self, casos):
        e = ejecutar(casos, "cadena", [("test_falla", "alternativa", "test_falla"), ("test_pasa", "parar")])
        assert estados(e) == ["fallo", "omitido"]

    def test_reintentar_recupera_un_test_inestable(self, casos):
        e = ejecutar(casos, "cadena", [("test_a_la_segunda", "reintentar")])
        assert estados(e) == ["recuperado"]
        assert [i["ok"] for i in e.pasos[0]["intentos"]] == [False, True]

    def test_resultados_por_test_y_reporte(self, casos):
        e = ejecutar(casos, "cadena", [("test_falla", "continuar")])
        intento = e.pasos[0]["intentos"][0]
        assert intento["tests"][0]["estado"] == "fallo" and "fallo a proposito" in intento["tests"][0]["mensaje"]
        assert intento["reporte"].endswith("reporte.html")
        assert (e.carpeta / "paso-1-principal" / "reporte.html").exists()


class TestParalelo:
    def test_corre_a_la_vez(self, casos):
        e = ejecutar(casos, "paralelo", [("test_lento", "parar")] * 3, simultaneos=3)
        assert estados(e) == ["ok", "ok", "ok"]
        suma = sum(p["duracion"] for p in e.pasos)
        total = max(ev.get("duracion", 0) for ev in e.eventos_desde(0) if ev["tipo"] == "fin")
        assert total < suma * 0.7, f"total {total}s vs suma {suma}s: no corrieron en paralelo"

    def test_un_fallo_no_para_a_los_demas(self, casos):
        e = ejecutar(casos, "paralelo", [("test_falla", "parar"), ("test_pasa", "parar")])
        assert estados(e) == ["fallo", "ok"] and e.estado == "fallo"


class TestParar:
    def test_parar_mata_el_proceso_y_omite_lo_pendiente(self, casos):
        objetivo, creadas = casos
        plan = motor.validar_plan({"modo": "cadena", "opciones": {"headless": True}, "pasos": [
            {"objetivo": objetivo("test_eterno")}, {"objetivo": objetivo("test_pasa")}]})
        e = motor.Ejecucion(plan)
        creadas.append(e)
        e.iniciar()
        while e.pasos[0]["estado"] != "ejecutando" or not e._procesos:
            time.sleep(0.1)
        inicio = time.time()
        e.parar()
        assert e.esperar(timeout=30) == "parada" and time.time() - inicio < 15
        assert estados(e) == ["parado", "omitido"]


class TestValidacion:
    @pytest.mark.parametrize("datos, error", [
        ({"modo": "raro", "pasos": [{"objetivo": "tests"}]}, "Modo"),
        ({"pasos": []}, "al menos un test"),
        ({"pasos": [{"objetivo": "run.py"}]}, "no existe dentro de tests"),
        ({"pasos": [{"objetivo": "tests/../conftest.py"}]}, "no existe dentro de tests"),
        ({"pasos": [{"objetivo": "tests", "si_falla": "rezar"}]}, "si falla"),
        ({"pasos": [{"objetivo": "tests", "si_falla": "alternativa"}]}, "alternativo"),
        ({"pasos": [{"objetivo": "tests"}], "opciones": {"browser": "netscape"}}, "Navegador"),
    ])
    def test_errores_claros(self, datos, error):
        with pytest.raises(ValueError, match=error):
            motor.validar_plan(datos)

    def test_plan_valido_con_test_real(self):
        plan = motor.validar_plan({"pasos": [{"objetivo": "tests/framework/test_componentes.py"}],
                                   "opciones": {"simultaneos": 99, "slowmo": -5}})
        assert plan.opciones.simultaneos == 8 and plan.opciones.slowmo == 0

    def test_guardar_cadena(self, tmp_path, monkeypatch):
        monkeypatch.setattr(motor, "DIR_CADENAS", tmp_path)
        with pytest.raises(ValueError, match="nombre"):
            motor.guardar_cadena({"nombre": "../fuera", "pasos": [{"objetivo": "tests"}]})
        motor.guardar_cadena({"nombre": "Regresión login", "pasos": [{"objetivo": "tests/admin"}]})
        assert [c["nombre"] for c in motor.listar_cadenas()] == ["Regresión login"]


class TestServidor:
    @pytest.fixture
    def puerto(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        yield srv.server_address[1]
        srv.shutdown()

    def pedir(self, puerto, metodo, ruta, cabeceras=None, cuerpo=None):
        conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=10)
        conexion.request(metodo, ruta, body=cuerpo, headers=cabeceras or {})
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.read()

    def test_sirve_la_ui_y_el_arbol(self, puerto):
        estado, cuerpo = self.pedir(puerto, "GET", "/api/pruebas")
        arbol = json.loads(cuerpo)
        assert estado == 200 and "framework" in [c["nombre"] for c in arbol["carpetas"]]
        assert self.pedir(puerto, "GET", "/")[0] == 200

    def test_rechaza_otro_host(self, puerto):
        assert self.pedir(puerto, "GET", "/api/pruebas", {"Host": "malo.example:80"})[0] == 403

    def test_rechaza_post_desde_otra_web(self, puerto):
        cuerpo = json.dumps({"pasos": [{"objetivo": "tests"}]})
        estado, _ = self.pedir(puerto, "POST", "/api/ejecuciones",
                               {"Origin": "https://malo.example", "Content-Type": "application/json"}, cuerpo)
        assert estado == 403

    def test_plan_invalido_devuelve_400_con_mensaje(self, puerto):
        estado, cuerpo = self.pedir(puerto, "POST", "/api/ejecuciones", {"Content-Type": "application/json"},
                                    json.dumps({"pasos": [{"objetivo": "run.py"}]}))
        assert estado == 400 and "no existe" in json.loads(cuerpo)["error"]

    def test_no_sirve_archivos_fuera_de_reportes(self, puerto):
        assert self.pedir(puerto, "GET", "/reportes/../../.env")[0] == 404
        assert self.pedir(puerto, "GET", "/reportes/%2e%2e/%2e%2e/.env")[0] == 404


class TestK6:
    """Pasos de k6: scripts temporales en carga/ (sin peticiones HTTP, no tocan la API)."""

    @pytest.fixture
    def script(self):
        creados = []

        def crear(cumple: bool) -> str:
            ruta = motor.DIR_CARGA / f"_prueba_motor_{len(creados)}_{int(time.time() * 1000)}.js"
            ruta.write_text(
                "import { check } from 'k6';\n"
                "export const options = { vus: 1, iterations: 3, thresholds: { checks: ['rate>0.99'] } };\n"
                f"export default function () {{ check(1, {{ 'cuadra': () => {str(cumple).lower()} }}); }}\n",
                encoding="utf-8",
            )
            creados.append(ruta)
            return ruta.relative_to(run.RAIZ).as_posix()

        yield crear
        for ruta in creados:
            ruta.unlink(missing_ok=True)

    def ejecutar(self, pasos):
        e = motor.Ejecucion(motor.validar_plan({"modo": "cadena", "pasos": pasos, "opciones": {"headless": True}}))
        e.iniciar()
        e.esperar(timeout=120)
        shutil.rmtree(e.carpeta, ignore_errors=True)
        return e

    @pytest.mark.skipif(motor.ruta_k6() is None, reason="k6 no está instalado")
    def test_umbrales_cumplidos(self, script):
        e = self.ejecutar([{"objetivo": script(True)}])
        intento = e.pasos[0]["intentos"][0]
        assert e.pasos[0]["estado"] == "ok" and intento["codigo"] == 0
        assert intento["tests"] == [{"nombre": "checks: rate>0.99", "clase": "umbral k6", "duracion": 0, "estado": "ok", "mensaje": ""}]
        assert intento["metricas"]["checks_pct"] == 100.0
        assert e.pasos[0]["dashboard_vivo"] is None       # el dashboard en vivo se cierra al terminar
        # (el dashboard exportado solo se genera con peticiones HTTP; aqui no hay, se comprueba con carga/ en la UI)

    @pytest.mark.skipif(motor.ruta_k6() is None, reason="k6 no está instalado")
    def test_umbral_no_cumplido_es_fallo_y_activa_el_plan_b(self, script):
        e = self.ejecutar([{"objetivo": script(False), "si_falla": "alternativa", "alternativa": script(True)}])
        principal, alternativa = e.pasos[0]["intentos"]
        assert principal["codigo"] == 99 and principal["tests"][0]["estado"] == "fallo"
        assert "Valor real: 0" in principal["tests"][0]["mensaje"]
        assert alternativa["ok"] and e.pasos[0]["estado"] == "recuperado"

    def test_sin_k6_avisa_y_falla(self, script, monkeypatch):
        monkeypatch.setattr(motor, "ruta_k6", lambda: None)
        e = self.ejecutar([{"objetivo": script(True)}])
        assert e.pasos[0]["estado"] == "fallo" and "no está instalado" in e.pasos[0]["intentos"][0]["aviso"]

    @pytest.mark.parametrize("objetivo", ["carga/lib/perfiles.js", "carga/../run.py", "carga/no_existe.js", "carga"])
    def test_solo_scripts_de_carga(self, objetivo):
        assert motor.resolver(objetivo) is None

    def test_perfil_por_defecto_humo_y_desconocido(self):
        plan = motor.validar_plan({"pasos": [{"objetivo": "carga/salud.js"}]})
        assert plan.pasos[0]["perfil"] == "humo"
        with pytest.raises(ValueError, match="perfil 'brutal'"):
            motor.validar_plan({"pasos": [{"objetivo": "carga/salud.js", "perfil": "brutal"}]})

    def test_carga_pesada_solo_contra_api_local(self, monkeypatch):
        monkeypatch.setattr(motor.config, "API_URL", "https://tienda-real.example.com")
        monkeypatch.delenv("PERMITIR_CARGA_REMOTA", raising=False)
        for perfil in motor.PERFILES_PESADOS:
            with pytest.raises(ValueError, match="solo se permite contra una API local"):
                motor.validar_plan({"pasos": [{"objetivo": "carga/salud.js", "perfil": perfil}]})
        motor.validar_plan({"pasos": [{"objetivo": "carga/salud.js", "perfil": "humo"}]})      # humo si
        monkeypatch.setenv("PERMITIR_CARGA_REMOTA", "1")
        motor.validar_plan({"pasos": [{"objetivo": "carga/salud.js", "perfil": "estres"}]})    # con permiso explicito si

    def test_listar_scripts_con_descripcion(self):
        scripts = {s["nombre"]: s for s in motor.listar_scripts_carga()}
        assert "catalogo.js" in scripts and "perfiles.js" not in scripts
        assert scripts["catalogo.js"]["descripcion"].startswith("Navegar por el catalogo")


class TestDatoManual:
    """Un test que usa input(): el banco publica la pregunta y le pasa la respuesta del dialogo."""

    @pytest.fixture
    def pide_codigo(self, tmp_path, monkeypatch):
        archivo = tmp_path / "test_pide.py"
        archivo.write_text(
            "def test_pide_codigo():\n"
            "    codigo = input('Escribe el código que te hemos enviado: ')\n"
            "    assert codigo == '123456', f'código recibido: {codigo!r}'\n",
            encoding="utf-8",
        )
        ruta = archivo.as_posix()
        monkeypatch.setattr(run, "resolver_objetivo", lambda o: o if o.startswith(ruta) else None)
        ejecuciones = []

        def lanzar():
            e = motor.Ejecucion(motor.validar_plan({"pasos": [{"objetivo": ruta}], "opciones": {"headless": True}}))
            ejecuciones.append(e)
            e.iniciar()
            limite = time.time() + 60
            while not e.pasos[0]["pregunta"] and e.estado == "ejecutando" and time.time() < limite:
                time.sleep(0.1)
            return e

        yield lanzar
        for e in ejecuciones:
            e.parar()
            shutil.rmtree(e.carpeta, ignore_errors=True)

    def test_la_respuesta_llega_al_test_y_no_al_registro(self, pide_codigo):
        e = pide_codigo()
        pregunta = e.pasos[0]["pregunta"]
        assert pregunta and pregunta["mensaje"] == "Escribe el código que te hemos enviado:"
        e.responder(0, pregunta["id"], "123456")
        assert e.esperar(60) == "ok"
        registro = " ".join(ev.get("texto", "") for ev in e.eventos_desde(0) if ev["tipo"] == "log")
        assert "[ESPERANDO] Escribe el código" in registro and "123456" not in registro
        assert e.pasos[0]["pregunta"] is None

    def test_cancelar_hace_fallar_el_test_con_un_mensaje_claro(self, pide_codigo):
        e = pide_codigo()
        e.responder(0, e.pasos[0]["pregunta"]["id"], None)
        assert e.esperar(60) == "fallo"
        assert "Cancelaste el dato" in e.pasos[0]["intentos"][0]["tests"][0]["mensaje"]

    def test_responder_a_una_pregunta_que_ya_no_existe(self, pide_codigo):
        e = pide_codigo()
        with pytest.raises(ValueError, match="ya no está esperando"):
            e.responder(0, 999, "x")
        with pytest.raises(ValueError, match="no existe"):
            e.responder(7, 1, "x")

import base64
import pytest
from typing import Generator
from playwright.sync_api import Page

from core.config import RAIZ
from core.informe_fallo import guardar_fallo
from pages.aplicacion import Aplicacion


@pytest.fixture(autouse=True)
def _vigilar_pagina(request):
    """Mientras corre un test con navegador, apunta los errores de consola y las peticiones fallidas (para el informe de fallo)."""
    registro = {"consola": [], "red": []}
    request.node._registro_pagina = registro
    if "page" not in request.fixturenames:      # tests sin navegador: no se abre uno solo para vigilarlo
        yield
        return
    page: Page = request.getfixturevalue("page")
    page.on("console", lambda m: registro["consola"].append(f"[{m.type}] {m.text}"))
    page.on("pageerror", lambda exc: registro["consola"].append(f"[error de la página] {exc}"))
    page.on("requestfailed", lambda r: registro["red"].append(f"{r.method} {r.url} -> {r.failure}"))
    page.on("response", lambda r: r.status >= 400 and registro["red"].append(f"{r.request.method} {r.url} -> {r.status}"))
    yield


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Si una prueba falla (preparándola o ejecutándola), guarda su informe en reports/fallos/<test>_<fecha>_<paso>/
    con capturas de todas las ventanas abiertas, y mete la primera captura en el reporte HTML de pytest.
    Corre antes de cerrar el navegador, así que la captura muestra la pantalla tal y como estaba al fallar.
    """
    outcome = yield
    report = outcome.get_result()
    if not report.failed or report.when not in ("setup", "call"):
        return

    carpeta = guardar_fallo(item, report, getattr(item, "_registro_pagina", None))
    if carpeta is None:
        return
    print(f"\n[FALLO] Informe guardado en {carpeta.relative_to(RAIZ).as_posix()}/informe.html")
    pytest_html = item.config.pluginmanager.getplugin("html")
    captura = carpeta / "captura-1.png"
    if pytest_html and captura.exists():
        imagen = base64.b64encode(captura.read_bytes()).decode()   # en base64 para que el reporte siga siendo un solo archivo
        report.extras = [*getattr(report, "extras", []), pytest_html.extras.html(
            f'<div><img src="data:image/png;base64,{imagen}" alt="Captura al fallar" style="width:600px;height:auto;" '
            f'onclick="window.open(this.src)" align="right"/></div>')]


# Configuraciones globales que aplicarán a todas las pruebas
@pytest.fixture(scope="session", autouse=True)
def configuracion_global():
    """Se ejecuta una sola vez antes de toda la suite."""
    print("\n[INFO] Inicializando entorno de pruebas automatizadas...")
    yield
    print("\n[INFO] Finalizando ejecución y limpiando recursos...")


@pytest.fixture(scope="function")
def app(page: Page) -> Generator[Aplicacion, None, None]:
    """La tienda en la ventana de esta prueba. Ver pages/aplicacion.py para las pages que ofrece."""
    yield Aplicacion(page)

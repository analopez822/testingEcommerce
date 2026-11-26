from playwright.sync_api import expect

from flows.auth import abrir_administracion, abrir_mi_cuenta
from flows.cuenta import abrir_primer_pedido
from pages.aplicacion import Aplicacion



class TestSoportePage:
    """Suite de pruebas para la pagina Soporte."""

    def test_consulta(self, app: Aplicacion):
        # usuario crea una nueva consulta, super admin responde, usuario ve respuesta y dar por resuelta
        abrir_mi_cuenta(app)
        app.mi_cuenta.soporte.abrir()
        app.mi_cuenta.soporte.abrir_primer_pedido()
        app.page.wait_for_timeout(2000)


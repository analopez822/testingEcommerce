from playwright.sync_api import expect

from flows.auth import abrir_administracion, abrir_mi_cuenta
from flows.cuenta import abrir_primer_pedido
from pages.aplicacion import Aplicacion
from components.ag_grid import *



class TestSeguridadPage:
    """Suite de pruebas para la pagina Seguridad."""

    def test_cambiar_contrasenia(self, app: Aplicacion):
        ''' usuario cambia su contraseña '''
        abrir_mi_cuenta(app)   # porque no lleva app.?? Es un flow
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.cambiar_contrasenia("contrasenia123", "contrasenia456", "contrasenia456")
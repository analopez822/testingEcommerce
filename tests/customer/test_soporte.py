from playwright.sync_api import expect

from flows.auth import abrir_administracion, abrir_mi_cuenta
from flows.cuenta import abrir_primer_pedido
from pages.aplicacion import Aplicacion
from components.ag_grid import *



class TestSoportePage:
    """Suite de pruebas para la pagina Soporte."""

    def test_consulta(self, app: Aplicacion):
        # usuario crea una nueva consulta, super admin responde, usuario ve respuesta y dar por resuelta
        abrir_mi_cuenta(app)   # porque no lleva app.?? Es un flow
        app.mi_cuenta.soporte.abrir()
        # app.mi_cuenta.soporte.describir()
        app.mi_cuenta.soporte.crear_consulta("Nueva framework", "Aprendiendo donde estan las cosas en la nueva framework")
        consulta = app.mi_cuenta.soporte.abrir_primera_consulta().split()[0]
        # consulta = consulta.split()
        # consulta = consulta[0]
        app.page.wait_for_timeout(2000)

        admin = app.nueva_sesion()
        abrir_administracion(admin)
        # abriendo Tickets para contestar
        tickets = admin.mi_cuenta.tickets
        tickets.abrir()
        tickets.grid.iterar_table_con_boton_siguiente(consulta)
        tickets.debe_ver(consulta)




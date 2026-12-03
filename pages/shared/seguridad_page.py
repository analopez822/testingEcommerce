from playwright.sync_api import Page

from components.chat import ChatDialogo
from core.base_page import BasePage
from core.vocabulario import Panel
from pages.shared.cuenta.datos import DatosSeccion
from pages.shared.cuenta.devoluciones import DevolucionesSeccion
from pages.shared.cuenta.direcciones import DireccionesSeccion
from pages.shared.cuenta.pedidos import PedidosSeccion
from pages.shared.cuenta.soporte import SoporteSeccion
from pages.shared.cuenta.tickets import TicketsSeccion


class SeguridadPage(BasePage):
    """
    Locators y metodos de la pagina Seguridad (Mi cuenta > Seguridad).

    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.cambiar_contrasenia = "Cambiar contraseña"
        self.doble_factor = "Doble factor"
        self.llaves_acceso = "Llaves de acceso"
        self.dispositivos = "Dispositivos"



    def recorrer_panel(self) -> None:
        """Pulsa uno a uno los enlaces del panel izquierdo del cliente."""
        for enlace in Panel.CUENTA_CLIENTE:
            self.click_link(enlace)
from playwright.sync_api import Page

from core.base_page import BasePage
from core.vocabulario import Boton, Campo, Panel
from components.ag_grid import AgGrid



class TicketsSeccion(BasePage):
    """Mi cuenta > Administracion > Tickets:  lista tickets"""

    def __init__(self, page: Page):
        super().__init__(page)
        self.grid = AgGrid(page)

        # locators lista de consultas
        self._tickets_header: str = "Consultas de los clientes."
        self._prefijo_ticket: str = "T-2026-"
        self._boton_siguiente: str = ""

    def abrir(self) -> None:
        self.click_link(Panel.TICKETS)
        self.debe_ver(self._tickets_header)

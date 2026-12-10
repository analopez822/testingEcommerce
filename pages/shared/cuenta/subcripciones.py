from playwright.sync_api import Page

from core.base_page import BasePage
from core.vocabulario import Boton, Campo, Panel
from components.centralizacion import Components




class Subcripciones(BasePage):
    """Mi cuenta > Subcripciones:  con planes de suscripcion, ver detalles, editar plan y revocar plan."""

    def __init__(self, page: Page):
        super().__init__(page)
        #self.lista_tarjetas = ListaTarjetas(page)
        self.components = Components(page)

        # locators lista de consultas
        self._consultas_header: str = "Tus consultas con la tienda."
        self._prefijo_consulta: str = "T-2026-"
        self._boton_nueva_consulta: str = "Nueva consulta"

        def test_prueba(self):
            self.components.card_subcriptions().refresh_table()
            self.components.ag_grid()
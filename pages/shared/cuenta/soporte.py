from playwright.sync_api import Page

from core.base_page import BasePage
from core.vocabulario import Boton, Campo, Panel


class SoporteSeccion(BasePage):
    """Mi cuenta > Soporte:  lista consultas, detalle de una consulta, responder, dar por resuelta. Nueva consulta."""

    def __init__(self, page: Page):
        super().__init__(page)

        # locators lista de consultas
        self._consultas_header: str = "Tus consultas con la tienda."
        self._prefijo_consulta: str = "T-2026-"
        self._boton_nueva_consulta: str = "Nueva consulta"
        self._enviar_consulta_boton: str = "Enviar consulta"
        self._link_volver_a_soporte: str = "Volver a soporte"

        # locators consulta: responder, dar por resuelta
        self._caja_respuesta: str = "textarea[data-slot='textarea'][placeholder='Escribe tu respuesta']"
        self._dialogo_consulta_resuelta: str = "¿Dar la consulta por resuelta?"
        self._consulta_cerrada_toast: str = "Consulta cerrada"       ####
        self._respuesta_enviada_toast: str = "Respuesta enviada"     ####


    # login
    # mi cuenta
    # soporte


    # def crear_nueva_consulta(self) -> str:
    #     """Entra en el detalle de la primera consulta de la lista y devuelve su texto (ej: 'Pedido P-2026-4274')."""
    #     consulta = self.buscar_por_texto(self._prefijo_consulta).first.text_content()
    #     print(consulta)
    #     consulta.
    #     self.debe_ver(self._link_volver_a_pedidos)
    #     return consulta
    #
    # def comprobar_primera_consulta_en_lista(self):
    #     """  """
    #
    # def abrir_consulta_responder(self):
    #     """  """
    #
    # def abrir_consulta_dar_por_resuelta(self):
    #     """  """





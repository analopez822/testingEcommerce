from playwright.sync_api import Page

from core.base_page import BasePage
from core.vocabulario import Boton, Campo, Panel
from components.lista_tarjetas import ListaTarjetas



class SoporteSeccion(BasePage):
    """Mi cuenta > Soporte:  lista consultas, detalle de una consulta, responder, dar por resuelta. Nueva consulta."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.lista = ListaTarjetas(page)

        # locators lista de consultas
        self._consultas_header: str = "Tus consultas con la tienda."
        self._prefijo_consulta: str = "T-2026-"
        self._boton_nueva_consulta: str = "Nueva consulta"

        # locators formulario nueva consulta
        self._dialogo_nueva_consulta: str = "Abrir una consulta"
        self._asunto: str = Campo.ASUNTO
        self._cuentanos: str = Campo.CUENTANOS
        self._enviar_consulta_boton: str = "Enviar consulta"
        self._consulta_enviada_toast: str = "Consulta enviada"
        self._link_volver_a_soporte: str = "Volver a soporte"

        # locators para tickets
        self._header_tickets: str = "Consultas de los clientes."


        # locators consulta: responder, dar por resuelta
        self._caja_respuesta: str = "textarea[data-slot='textarea'][placeholder='Escribe tu respuesta']"
        self._dialogo_consulta_resuelta: str = "¿Dar la consulta por resuelta?"
        self._consulta_cerrada_toast: str = "Consulta cerrada"       #### puede que vaya a vocabulario
        self._respuesta_enviada_toast: str = "Respuesta enviada"     #### puede que vaya a vocabulario


    def abrir(self) -> None:
        self.click_link(Panel.SOPORTE)
        self.debe_ver(self._consultas_header)

    def describir(self) -> None:
        self.lista.describir("consultas", "Informacion de la consulta:")

    def abrir_primera_consulta(self) -> str:
        """Entra en el detalle de la primera consulta de la lista y devuelve su texto (ej: 'Consulta T-2026-4274')."""
        consulta = self.buscar_por_texto(self._prefijo_consulta).first.text_content()
        print(consulta)
        fila_consulta = self.buscar_por_texto(self._prefijo_consulta).first.click()
        self.debe_ver(self._link_volver_a_soporte)
        return consulta

    def crear_consulta(self, asunto: str, cuentanos: str ) -> str:
        """ Ya en Soporte, hace click en Nueva Consulta y rellena el formulario)."""
        self.click_boton(self._boton_nueva_consulta)
        self.debe_ver(self._dialogo_nueva_consulta)
        self.fill_box(self._asunto, asunto)
        self.fill_box(self._cuentanos, cuentanos)
        self.click_boton(self._enviar_consulta_boton)
        self.debe_ver(self._consulta_enviada_toast)


    def abrir_tickets(self) -> None:
        self.click_link(Panel.TICKETS)
        self.debe_ver(self._header_tickets)



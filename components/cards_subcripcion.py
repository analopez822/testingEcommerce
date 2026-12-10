from typing import Any, List, Literal, Optional, Union

from playwright.sync_api import Page


class CardsSubscription:
    """
    Componente de las cards de suscripcion, que se usan en la pagina de suscripcion
    y en la pagina de administracion de suscripciones.
    """

    def __init__(self, page: Page):
        self.page: Page = page
        self._card: str = 'div[data-slot="card"]'
        self._card_title: str = 'div[data-slot="card-title"]'
        self._status: str = 'span[data-slot="badge"]'
        self._editar_plan: str = "Editar plan"





    def refresh_table(self):
        button = self.page.locator('button[aria-label="Actualizar lista"]')  # ==> CSS
        button.click()
        self.page.wait_for_timeout(3000)
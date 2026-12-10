from playwright.sync_api import Page

from core.base_page import BasePage
from components.cards_subcripcion import CardsSubscription
from components.ag_grid import AgGrid
from components.chat import ChatDialogo
from components.lista_tarjetas import ListaTarjetas




class Components(BasePage):
    """ exportar/centralizar todos los componentes"""

    def __init__(self, page: Page):
        super().__init__(page)
        self.page=page
        # self.card_subscription = CardsSubscription(page)
        # self.ag_grid = AgGrid(page)
        # self.chat = ChatDialogo(page)
        # self.lista_tarjetas = ListaTarjetas(page)

    def card_subcriptions(self) -> CardsSubscription:
        return CardsSubscription(self.page)

    def ag_grid(self) -> AgGrid:
        return AgGrid(self.page)

    def chat(self) -> ChatDialogo:
        return ChatDialogo(self.page)

    def lista_tarjetas(self) -> ListaTarjetas:
        return ListaTarjetas(self.page)

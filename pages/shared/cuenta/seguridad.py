from playwright.sync_api import Page

from components.lista_tarjetas import ListaTarjetas
from core.base_page import BasePage
from core.vocabulario import Panel, Campo, Boton, Mensaje


class SeguridadSeccion(BasePage):
    """
    Locators y metodos de la pagina Seguridad (Mi cuenta > Seguridad).
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.lista = ListaTarjetas(page)

        # locators de las cuatro secciones de Seguridad (cambiar contraseña, doble factor, llaves de acceso y dispositivos)
        self._cambiar_contrasenia = "Cambiar contraseña"
        self._doble_factor = "Doble factor"
        self._llaves_acceso = "Llaves de acceso"
        self._dispositivos = "Dispositivos"

        # locators de doble factor
        self._boton_activar_doble_factor = "Activar doble factor"  ########
        self._boton_desactivar_doble_factor = "Desactivar doble factor"  ########
        self._boton_confirmar_activar = "Confirmar y activar"
        self._toast_doble_factor_activado = "Doble factor activado"
        self._toast_doble_factor_desactivado = "Doble factor desactivado"
        self._codigos_recuperacion = "Guarda tus códigos de recuperación"
        self._boton_codigos_guardados = "Ya los he guardado"
        self._dialogo_desactivar_doble_factor = "Tu cuenta quedará protegida solo con la contraseña."
        self._boton_verificar = "Verificar"

        # locators de llaves de acceso
        self._boton_aniadir_llave_acceso = "Añadir llave de acceso"  ########
        self._boton_cerrar_demas_sesiones = "Cerrar las demás sesiones"  #########
        self._caja_nombre_llave = "input[name='name']"
        self._boton_eliminar_llave = "Eliminar Este dispositivo"
        self._mensaje_llave_acceso_creada = "Llave de acceso creada"  #######
        self._dialogo_eliminar_dispositivo = "¿Eliminar Este dispositivo?"  #######
        self._mensaje_dispositivo_eliminado = "Este dispositivo se ha eliminado"  #######

        # locators de dispositivos
        self._dialogo_cerrar_sesion = "Se cerrará la sesión en todos tus dispositivos excepto en este."
        self._confirmacion_sesiones_cerradas = "Se han cerrado "     #"Se han cerrado \\d+ sesiones"    r"Se han cerrado \d+ sesiones"
        self._dialogo_revocar_sesion = "Se cerrarán sus sesiones y tendrá que volver a iniciar sesión con contraseña."
        self._confirmacion_revocar = "Chrome en Windows se ha revocado"


    def abrir(self) -> None:
        self.click_link(Panel.SEGURIDAD)
        self.debe_ver(self._cambiar_contrasenia)
        self.debe_ver(self._doble_factor)
        self.debe_ver(self._llaves_acceso)
        self.debe_ver(self._dispositivos)

    def cambiar_contrasenia(self, current_password: str, new_password: str, confirm_new_password: str) -> None:
        """Rellena el formulario de cambio de contraseña y lo envia."""
        self.fill_box(Campo.CURRENT_PASSWORD, current_password)
        self.fill_box(Campo.NEW_PASSWORD, new_password)
        self.fill_box(Campo.CONFIRM_NEW_PASSWORD, confirm_new_password)
        self.click_boton(Boton.ACTUALIZAR_CONTRASENIA)
        self.debe_ver(Mensaje.CONTRASENIA_ACTUALIZADA)

    def doble_factor_activar(self) -> None:
        """Activa el doble factor de seguridad."""
        self.click_boton(self._boton_activar_doble_factor)
        self.debe_ver("Pide un código de tu app autenticadora además de la contraseña.")
        codigo = input("Introduce el código de doble factor de la app autenticadora: ")
        self.fill_box(Campo.CODIGO_OTP, codigo)  # Simulamos un código de doble factor
        self.page.wait_for_timeout(3000)
        self.click_boton(self._boton_confirmar_activar)
        self.debe_ver(self._toast_doble_factor_activado)
        self.debe_ver(self._codigos_recuperacion)

    def doble_factor_comprobar_desactivar(self) -> None:
        """Desactiva el doble factor de seguridad, y comprueba que ha sido activado correctamente (porque tiene que logearse con doble factor)."""
        self.click_boton(Boton.DESACTIVAR)
        self.debe_ver(self._dialogo_desactivar_doble_factor)
        self.click_boton(Boton.DESACTIVAR)
        contrasenia = input("Introduce tu contraseña para confirmar la desactivación del doble factor: ")   # ???
        self.fill_box(Campo.PASSWORD, contrasenia)
        codigo = input("Introduce el código de doble factor para confirmar desactivación: ")
        self.fill_box(Campo.CODIGO_OTP, codigo)
        self.click_boton(Boton.DESACTIVAR)
        self.debe_ver(self._toast_doble_factor_desactivado)

    def llaves_acceso_aniadir(self) -> None:
        """Aniade llaves de acceso."""
        self.click_boton(self._boton_aniadir_llave_acceso)
        self.fill_box(self._caja_nombre_llave, "Este dispositivo")
        self.click_boton(Boton.CREAR)
        # manual typing here, needs to be done within 3 seconds
        confirmacion = input("Has terminado ya de meter el codigo de tu ordenador? (y/n): ")
        #self.page.wait_for_timeout(6000)
        if confirmacion.lower() == "y":
            self.debe_ver(self._mensaje_llave_acceso_creada)
        else:
            print("No se ha podido comprobar la creación de la llave de acceso porque no se ha introducido el código a tiempo.")
            self.page.wait_for_timeout(3000)

    def llaves_acceso_eliminar(self) -> None:
        """Elimina llaves de acceso."""
        # self.describir_llaves_acceso()   # check there's at least one entry in Llave de acceso list
        # self.lista.describir("Llaves de acceso", "Llave: ")
        self.click_boton(self._boton_eliminar_llave)
        self.debe_ver(self._dialogo_eliminar_dispositivo)
        self.click_boton(Boton.ELIMINAR)
        self.debe_ver(self._mensaje_dispositivo_eliminado)

    def dispositivos_revocar_sesion(self) -> None:
        """Revoca la sesión de un dispositivo."""
        # self.describir_llaves_acceso()   # check there's at least one entry in Llave de acceso list
        self.click_boton(Boton.REVOCAR)
        self.debe_ver(self._dialogo_revocar_sesion)
        self.click_boton(Boton.REVOCAR)
        self.debe_ver(self._confirmacion_revocar)

    def dispositivos_cerrar_sessiones(self) -> None:
        """Cierra las demás sesiones."""
        # self.describir_llaves_acceso()   # check there's at least one entry in Llave de acceso list
        self.click_boton(self._boton_cerrar_demas_sesiones)
        self.debe_ver(self._dialogo_cerrar_sesion)
        self.click_boton(self._boton_cerrar_demas_sesiones)
        self.debe_ver(self._confirmacion_sesiones_cerradas)


    # import re
    #
    # mensaje = "Se han cerrado 19 sesiones"
    # patron = r"Se han cerrado \d+ sesiones"
    #          "Se han cerrado \\d+ sesiones"
    #
    # if re.fullmatch(patron, mensaje):
    #     print("Mensaje de confirmación válido")


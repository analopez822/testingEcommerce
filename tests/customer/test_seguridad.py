from playwright.sync_api import expect

from core import config
from flows.auth import abrir_mi_cuenta, abrir_mi_cuenta_doble_factor
from pages.aplicacion import Aplicacion




class TestSeguridadPage:
    """Suite de pruebas para la pagina Seguridad."""

    def test_cambiar_contrasenia(self, app: Aplicacion):
        ''' usuario cambia su contraseña '''
        # este test necesita cambiar manualmente la contraseña del usuario en .env, despues de que el test se ejecute  NO ES IDEAL
        abrir_mi_cuenta(app)   # porque no lleva app. porque es un flow
        app.mi_cuenta.seguridad.abrir()
        contrasenia = config.usuario("customer").contrasenia
        app.mi_cuenta.seguridad.cambiar_contrasenia(contrasenia, "1234567890a", "1234567890a")  # No reconoce 'rol'
        # app.mi_cuenta.seguridad.cambiar_contrasenia(contrasenia, "Mirianota8", "Mirianota8")
        app.page.wait_for_timeout(3000)

    def test_doble_factor_activar(self, app: Aplicacion):
        ''' usuario activa el doble factor de seguridad '''
        # necesita de intervencion manual del usuario para introducir el codigo de doble factor
        abrir_mi_cuenta(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.doble_factor_activar()
        app.page.wait_for_timeout(3000)

    def test_doble_factor_comprobar_desactivar(self, app: Aplicacion):
        ''' usuario desactiva el doble factor de seguridad '''
        # necesita de intervencion manual del usuario para introducir el codigo de doble factor y contraseña
        abrir_mi_cuenta_doble_factor(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.doble_factor_comprobar_desactivar()
        app.page.wait_for_timeout(3000)

    def test_llaves_acceso_aniadir(self, app: Aplicacion):
        ''' usuario aniade una llave de acceso '''
        abrir_mi_cuenta(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.llaves_acceso_aniadir()
        app.page.wait_for_timeout(3000)

    def test_llaves_acceso_eliminar(self, app: Aplicacion):
        ''' usuario elimina primera llave de acceso '''
        # necesita que exista al menos una llave de acceso en la lista.
        abrir_mi_cuenta(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.llaves_acceso_eliminar()
        app.page.wait_for_timeout(3000)

    def test_dispositivos_revocar_sesion(self, app: Aplicacion):
        ''' usuario revoca primer dispositivo de la lista '''
        # necesita que exista al menos dos dispositivos en la lista. Elimina el primero dispositivo.
        abrir_mi_cuenta(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.dispositivos_revocar_sesion()
        app.page.wait_for_timeout(3000)

    def test_dispositivos_cerrar_sesiones(self, app: Aplicacion):
        ''' usuario cierra demás sesiones '''
        # necesita que exista al menos dos dispositivos en la lista.
        abrir_mi_cuenta(app)
        app.mi_cuenta.seguridad.abrir()
        app.mi_cuenta.seguridad.dispositivos_cerrar_sessiones()
        app.page.wait_for_timeout(3000)